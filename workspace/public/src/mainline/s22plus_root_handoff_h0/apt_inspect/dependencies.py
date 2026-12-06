"""Compare the generated insserv boot dependency grammar as inert data."""
import hashlib
import re

NAME = r'[A-Za-z0-9_][A-Za-z0-9_.+-]*'
LIMIT = 1536
REFERENCE_HASH = 'f3c4c1a042b74b5e156bb6d3c47090cff219ac6accb9fae7dceff4a94a3d09e2'


def parse(data, *, optional_interactive=False):
    """Retain list and statement ordering as well as direct prerequisites."""
    text = data.decode('ascii')
    if not 0 < len(data) <= LIMIT or re.search(r'[^ -~\t\n]', text):
        raise ValueError('unsupported bytes')
    groups, rules, statements = {}, {}, []
    for raw in text.split('\n'):
        line = raw.strip(' \t')
        if not line:
            continue
        declaration = re.fullmatch(r'(TARGETS|INTERACTIVE)[ \t]*=[ \t]*(.*)', line)
        if declaration:
            table, operator = groups, '='
            name, rhs = declaration.groups()
        else:
            rule = re.fullmatch(rf'({NAME})[ \t]*:[ \t]*(.*)', line)
            if not rule:
                raise ValueError('unsupported statement')
            table, operator = rules, ':'
            name, rhs = rule.groups()
        terms = tuple(rhs.split())
        if name in table or len(set(terms)) != len(terms) or any(not re.fullmatch(NAME, t) for t in terms):
            raise ValueError('duplicate or unsupported dependency syntax')
        table[name] = terms
        statements.append(operator + name)
    if 'TARGETS' not in groups or (not optional_interactive and 'INTERACTIVE' not in groups):
        raise ValueError('incomplete group declarations')
    return groups, rules, statements


def delta(before, after):
    return dict(removed=sorted(before-after), added=sorted(after-before))


def compare(reference, actual):
    if len(reference) != 781 or hashlib.sha256(reference).hexdigest() != REFERENCE_HASH:
        raise ValueError('wrong PC reference')
    return compare_graph(reference, actual)


def compare_graph(reference, actual, *, optional_interactive=False):
    groups, rules, statements = parse(reference, optional_interactive=optional_interactive)
    try:
        new_groups, new_rules, new_statements = parse(actual, optional_interactive=optional_interactive)
    except ValueError as error:
        return dict(classification='unsupported-syntax', reason=str(error))
    # (dependent, prerequisite), not physical order in the file.
    def edges(table):
        return {(name, dep) for name, deps in table.items() for dep in deps}

    before_edges, after_edges = edges(rules), edges(new_rules)
    group_names = sorted(groups.keys() | new_groups.keys())
    membership = {k: delta(set(groups.get(k,())),set(new_groups.get(k,()))) for k in group_names}
    orders = dict(statements=statements != new_statements,
                  groups=[k for k in sorted(groups.keys() & new_groups.keys()) if set(groups[k]) == set(new_groups[k]) and groups[k] != new_groups[k]],
                  prerequisites=sorted(k for k in rules.keys() & new_rules.keys()
                                       if set(rules[k]) == set(new_rules[k]) and rules[k] != new_rules[k]))
    if actual == reference:
        classification = 'byte-identical'
    elif before_edges != after_edges:
        classification = 'direct-dependencies-changed'
    elif any(m["added"] or m["removed"] for m in membership.values()):
        classification = 'target-or-interactive-membership-changed'
    elif groups.keys() != new_groups.keys():
        classification = 'group-declarations-changed'
    elif rules.keys() != new_rules.keys():
        classification = 'rule-targets-changed'
    elif any(orders.values()):
        classification = 'ordering-changed-same-graph'
    else:
        classification = 'formatting-only'
    return dict(classification=classification, dependencies=delta(before_edges,after_edges),
                membership=membership, **(dict(group_declarations=delta(groups.keys(),new_groups.keys())) if optional_interactive else {}), rule_targets=delta(rules.keys(),new_rules.keys()), order=orders)


def decode(text, reference):
    lines = text.splitlines()
    if len(lines) < 4 or lines[-2:] != ['READ_COMPLETE','BOUND_END'] or not re.fullmatch(r'SUPER=[0-9a-f]{64}',lines[1]):
        raise ValueError('incomplete readback')
    if lines[0] == 'STATE=needs-recovery' and len(lines) == 4:
        return dict(filesystem='needs-recovery',superblock_sha256=lines[1][6:],comparison=None), None
    if lines[0] != 'STATE=clean' or len(lines) != 6:
        raise ValueError('unexpected filesystem report')
    fields = re.fullmatch(r'FILE=([1-9][0-9]{0,3}) ([0-9a-f]{64})', lines[2])
    if not fields:
        raise ValueError('invalid file description')
    size, sha = int(fields[1]), fields[2]
    if size > LIMIT or not re.fullmatch(r'HEX=[0-9a-f]{'+str(2*size)+'}',lines[3]):
        raise ValueError('invalid file encoding')
    actual = bytes.fromhex(lines[3][4:])
    if hashlib.sha256(actual).hexdigest() != sha:
        raise ValueError('file digest mismatch')
    return dict(filesystem='clean',superblock_sha256=lines[1][6:],bytes=size,sha256=sha,
                reference_sha256=REFERENCE_HASH,comparison=compare(reference,actual)), actual


PAIR_REFERENCES = {
    'start': (231, 'ec083d1d1331972cefc04db78a6e973949586e6419f6e7f0d0cf7bdb5d036661'),
    'stop': (347, '810347f6a40bae16d9c0c17850d9fce50a8c304dfbc67e4dde206f78e9ae90d1'),
}


def decode_pair(text, references):
    """Validate both complete records before publishing either private copy."""
    lines = text.splitlines()
    if len(lines)<4 or lines[-2:]!=['READ_COMPLETE','BOUND_END'] or not re.fullmatch(r'SUPER=[0-9a-f]{64}',lines[1]):
        raise ValueError('incomplete dependency pair frame')
    if set(references)!=set(PAIR_REFERENCES):
        raise ValueError('missing dependency reference')
    for name, data in references.items():
        if (len(data),hashlib.sha256(data).hexdigest()) != PAIR_REFERENCES[name]:
            raise ValueError('wrong PC reference for '+name)
    report = dict(superblock_sha256=lines[1][6:],files={})
    copies = {}
    records = iter(lines[2:-2])
    if lines[0]=='STATE=needs-recovery' and len(lines)==4:
        return dict(report,filesystem='needs-recovery'), copies
    if lines[0]!='STATE=clean':
        raise ValueError('invalid filesystem state')
    for name in PAIR_REFERENCES:
        label, sep, value = next(records,'').partition('=')
        if not sep or label!=name.upper():
            raise ValueError('missing or misordered file record')
        if value in ('absent','unsafe','oversize'):
            report['files'][name] = dict(status=value,comparison=None)
            continue
        fields = re.fullmatch(r'(0|[1-9][0-9]{0,2}) ([0-9a-f]{64})',value)
        if not fields or int(fields[1])>896:
            raise ValueError('invalid dependency pair file size')
        size, sha = int(fields[1]), fields[2]
        encoded = next(records,'')
        if not re.fullmatch(r'HEX=[0-9a-f]{'+str(size*2)+'}',encoded):
            raise ValueError('invalid dependency pair bytes')
        data = bytes.fromhex(encoded[4:])
        if hashlib.sha256(data).hexdigest()!=sha:
            raise ValueError('dependency pair file digest mismatch')
        copies[name] = data
        report['files'][name] = dict(status='regular',bytes=size,sha256=sha,reference_sha256=PAIR_REFERENCES[name][1],
                                     comparison=compare_graph(references[name],data,optional_interactive=True))
    if next(records,None) is not None:
        raise ValueError('trailing dependency record')
    return dict(report,filesystem='clean'), copies
