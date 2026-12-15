"""Read-only original-file verification, repeatable with a fresh output filename."""
from stage_common import *
import argparse
ap=argparse.ArgumentParser();ap.add_argument('--out',type=pathlib.Path,required=True);a=ap.parse_args()
snapshot=json.loads((STAGE/'original_files_before.json').read_text(encoding='utf-8'))
mismatches=[]
for relative,digest in snapshot.items():
 p=ROOT/relative
 if not p.is_file():mismatches.append({'path':relative,'reason':'missing'})
 elif sha(p)!=digest:mismatches.append({'path':relative,'reason':'SHA256 changed'})
result={'protected_files':len(snapshot),'mismatches':mismatches,'status':'PASS' if not mismatches else 'FAIL','private250_read':False,'scope':'Project tracked existing files, parent experiment and prior protected inventory; not a hash of every ignored local file or the private250 directory.'}
dump(a.out,result);print(json.dumps({'status':result['status'],'protected_files':len(snapshot),'mismatches':len(mismatches)}));sys.exit(bool(mismatches))
