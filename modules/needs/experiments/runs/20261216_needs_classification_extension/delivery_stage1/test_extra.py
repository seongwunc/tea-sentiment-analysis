"""Four additional acceptance checks; use a fresh run directory."""
from stage_common import *
from predict_offline import DeliveryPredictor
import argparse,ast
ap=argparse.ArgumentParser();ap.add_argument('--run-dir',type=pathlib.Path,required=True);a=ap.parse_args();out=a.run_dir.resolve()
if not out.is_relative_to(STAGE):raise ValueError('run-dir must remain inside delivery_stage1')
if out.exists():raise FileExistsError('Choose a fresh run directory')
out.mkdir(parents=True);checks=[]
for name,content in [('malformed','{ broken'),('missing',None)]:
 path=out/f'{name}_catalog.json'
 if content is not None:path.write_text(content,encoding='utf-8')
 p=DeliveryPredictor(catalog_path=path);r=p.one({'text':'希望减少甜度','doc_id':'DEMO_failure','source':'synthetic_functional_demo'})
 checks.append({'name':'catalog_'+name+'_fails_closed','passed':r['status']=='blocked_resource_error' and r['binary_prediction'] is None and r['human_confirmed'] is False,'result':r})
p=DeliveryPredictor();r=p.one({'text':'这杯奶茶太甜了，希望以后可以增加三分糖选项。','doc_id':'DEMO_nested','brand':'演示品牌','source':{'platform':'synthetic','ref':'demo_only'},'custom_trace':{'batch':'demo'}})
checks.append({'name':'nested_source_metadata_retained','passed':r['source']=={'platform':'synthetic','ref':'demo_only'} and r['input_metadata']['custom_trace']=={'batch':'demo'},'result':r})
for source in STAGE.glob('*.py'):ast.parse(source.read_text(encoding='utf-8-sig'))
checks.append({'name':'delivery_python_sources_syntax','passed':True})
report={'checks':checks,'passed':sum(x['passed'] for x in checks),'failed':sum(not x['passed'] for x in checks)}
dump(out/'test_results_extra.json',report);print(json.dumps({'passed':report['passed'],'failed':report['failed']}))
