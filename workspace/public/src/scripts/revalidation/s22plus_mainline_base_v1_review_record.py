"""Seal base-v1 review pins from an independent structured verdict."""
import argparse
from pathlib import Path

import s22plus_mainline_base_v1 as base_v1
import s22plus_mainline_profile_v1 as profile
from s22plus_native_records_v3 import publish, read, require


def generate(root, reviewer, scope, verdict_path, output):
    verdict = read(verdict_path)
    require(isinstance(verdict, dict), 'independent verdict must be a JSON object')
    findings = verdict.get('findings')
    require(verdict.get('verdict') == 'PASS_GO' and isinstance(findings, list)
            and all(isinstance(item, dict) and item.get('severity') in ('NIT', 'NON_BLOCKING')
                    for item in findings), 'independent verdict must be PASS_GO with zero blocking findings')
    require(reviewer.strip() and scope == base_v1.SCOPE, 'missing reviewer or wrong base-v1 review scope')
    return publish(output, dict(schema=profile.REVIEW_SCHEMA, verdict='PASS_GO', scope=scope,
                                reviewer=reviewer, findings=[], sources=base_v1.source_pins(root)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reviewer')
    parser.add_argument('scope')
    parser.add_argument('verdict', type=Path,
                        help='JSON with verdict and findings fields. Findings may carry NIT or NON_BLOCKING severity.')
    parser.add_argument('--output', type=Path, default=profile.ROOT / profile.BASE_V1_REVIEW)
    args = parser.parse_args()
    try:
        receipt = generate(profile.ROOT, args.reviewer, args.scope, args.verdict.absolute(), args.output.absolute())
    except (OSError, ValueError, TypeError) as error:
        parser.error(str(error))
    print(receipt['sha256'])


if __name__ == '__main__':
    main()
