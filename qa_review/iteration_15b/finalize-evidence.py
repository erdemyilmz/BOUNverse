import hashlib, json
from pathlib import Path

root = Path(__file__).parent
# Repair pre-existing Windows clipboard encoding in the report template only.
template = root / 'make-report.py'
text = template.read_text(encoding='utf8')
for char in ['—', '–', '→', 'ü', '×', '·', '…']:
    text = text.replace(char.encode('utf8').decode('cp1252'), char)
template.write_text(text, encoding='utf8')

ledger = json.loads((root / 'asset-audit-hashes.json').read_text(encoding='utf8'))
checks = []
for item in ledger:
    path = Path(item['file'])
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    checks.append(dict(id=item['id'], file=str(path), passHash=actual == item['sha256'], sha256=actual))
campus = Path('frontend/public/campus/campus.json')
campus_hash = hashlib.sha256(campus.read_bytes()).hexdigest()
result = dict(registeredAssetChecks=checks, allRegisteredUnchanged=all(c['passHash'] for c in checks),
              currentCampusSha256=campus_hash,
              matchesStartCampus=campus_hash == '030f3d84fea9d07b707b3fb685a8d86d22f14c5f4be76f645801a64c469fd766')
(root / 'final-asset-preservation.json').write_text(json.dumps(result, indent=2), encoding='utf8')
print(json.dumps({k: v for k, v in result.items() if k != 'registeredAssetChecks'}, indent=2))
assert result['allRegisteredUnchanged'] and result['matchesStartCampus']
