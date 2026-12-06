"""Compare the generated insserv boot dependency grammar as inert data."""
import hashlib
import re

NAME = r'[A-Za-z0-9_][A-Za-z0-9_.+-]*'
LIMIT = 1536
REFERENCE_HASH = 'f3c4c1a042b74b5e156bb6d3c47090cff219ac6accb9fae7dceff4a94a3d09e2'


def parse(data):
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
    if set(groups) != {'TARGETS', 'INTERACTIVE'}:
        raise ValueError('incomplete group declarations')
    return groups, rules, statements


def delta(before, after):
    return dict(removed=sorted(before-after), added=sorted(after-before))


def compare(reference, actual):
    if len(reference) != 781 or hashlib.sha256(reference).hexdigest() != REFERENCE_HASH:
        raise ValueError('wrong PC reference')
    groups, rules, statements = parse(reference)
    try:
        new_groups, new_rules, new_statements = parse(actual)
    except ValueError as error:
        return dict(classification='unsupported-syntax', reason=str(error))
    # (dependent, prerequisite), not physical order in the file.
    def edges(table):
        return {(name, dep) for name, deps in table.items() for dep in deps}

    before_edges, after_edges = edges(rules), edges(new_rules)
    membership = {k: delta(set(groups[k]),set(new_groups[k])) for k in groups}
    orders = dict(statements=statements != new_statements,
                  groups=[k for k in groups if set(groups[k]) == set(new_groups[k]) and groups[k] != new_groups[k]],
                  prerequisites=sorted(k for k in rules.keys() & new_rules.keys()
                                       if set(rules[k]) == set(new_rules[k]) and rules[k] != new_rules[k]))
    if actual == reference:
        classification = 'byte-identical'
    elif before_edges != after_edges:
        classification = 'direct-dependencies-changed'
    elif any(set(groups[k]) != set(new_groups[k]) for k in groups):
        classification = 'target-or-interactive-membership-changed'
    elif rules.keys() != new_rules.keys():
        classification = 'rule-targets-changed'
    elif any(orders.values()):
        classification = 'ordering-changed-same-graph'
    else:
        classification = 'formatting-only'
    return dict(classification=classification, dependencies=delta(before_edges,after_edges),
                membership=membership, rule_targets=delta(rules.keys(),new_rules.keys()), order=orders)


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
