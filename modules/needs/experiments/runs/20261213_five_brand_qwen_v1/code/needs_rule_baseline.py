"""Fixed transparent needs baseline. This is not sentiment classification.
No fitting, no LLM, no held-out test access. Patterns frozen before first dev run.
"""
import re

VERSION='needs_rules_v1_20261211'
RULES=[
 ('explicit_expectation',r'(?:希望|盼望|跪求|求求|能不能|可不可以|要是|什么时候能|快开到|快来我们|赶紧出|建议.{0,6}(?:改|换|加|减|出|提供|恢复|开))'),
 ('return_or_availability',r'(?:回归|返场|重新上架|恢复供应|重新开卖|买不到|喝不到|没得买|没有.{0,5}(?:无糖|低糖|选项)|不能.{0,4}(?:外卖|配送)|下架.{0,8}(?:可惜|哭|难过|喝不到)|(?:可惜|想喝).{0,12}下架)'),
 ('taste_dissatisfaction',r'(?:难喝|难吃|齁甜|齁死|甜死|甜腻|太甜|太苦|苦死|苦得|酸死|太酸|太腻|很腻|腻得|寡淡|淡如水|淡得|淡的要死|像(?:白开水|水一样)|跟水一样|没有.{0,3}(?:味道|奶味|茶味)|没什么.{0,3}(?:味|甜)|没啥.{0,3}(?:味|甜)|没奶味|没茶味|奶味.{0,4}(?:太淡|很淡|不足)|香精味|奶精味|糖精|糊嘴|颗粒感.{0,3}(?:重|强)|太稠|太硬|发酸|发霉|变质|异味|馊味|像.{0,3}烧焦)'),
 ('physical_discomfort',r'(?:失眠|心悸|心慌|拉肚子|腹泻|喝.{0,8}(?:头疼|头痛|胃疼|胃痛|难受|恶心|不舒服)|(?:舌头|胃).{0,5}(?:难受|不舒服))'),
 ('quality_quantity',r'(?:偷工减料|品控.{0,8}(?:差|问题|不稳|雷霆)|兑水|小料.{0,5}(?:太少|很少|偏少|不足)|(?:份量|分量|量).{0,3}(?:太少|很少|偏少|不足)|漏放|忘.{0,3}放|少放|堵吸管|不.{0,2}好吸|没.{0,3}煮熟|没到时间就拿|包装.{0,3}(?:差|没质感)|软趴趴|扎手|融化.{0,4}(?:快|严重)|化.{0,4}(?:太快|全)|全化了|不满杯)'),
 ('price_value',r'(?:太贵|好贵|很贵|贵死|贵得|贵的|不划算|不值|价格.{0,5}(?:高|贵)|性价比.{0,4}(?:低|差)|价格.{0,5}(?:涨|上涨)|涨价|不便宜|省钱|钱包|没.{0,3}优惠|不能用券|用不了券)'),
 ('service_fulfilment',r'(?:服务.{0,5}(?:差|不好|不行)|态度.{0,5}(?:差|不好|恶劣)|没.{0,3}服务意识|阴阳怪气|不耐烦|辱骂|骂.{0,4}神经病|不理人|无视|不回应|退款.{0,5}(?:不成功|失败|不给|不退)|不.{0,3}(?:退款|重做)|超时|等.{0,5}(?:小时|分钟)|等待.{0,5}(?:小时|分钟)|核销.{0,4}(?:难|费劲)|小程序.{0,6}(?:打不开|卡|错误))'),
]
# Negation suppresses only the matched local statement, never all later complaints.
NEGATION=r'(?:并不|不是|不算|不怎么|没有|没觉得|不会|不太|不|没)$'
WORK_ONLY=r'(?:排班|试岗|带新人|带教|用人成本|工资|起诉|校招|笔试|求职|招聘)'
CONSUMER_PROBLEM=r'(?:难喝|太甜|齁|心慌|退款|买不到|喝不到|顾客|消费者|品控|偷工减料|变质|服务态度)'


def configuration():
 return {'version':VERSION,'task':'binary consumer need including pain/expectation/advice/unmet; input sentence_text only','rules':[{'id':key,'pattern':pat} for key,pat in RULES],'local_negation_pattern':NEGATION,'work_context_pattern':WORK_ONLY,'work_consumer_override_pattern':CONSUMER_PROBLEM,'decision':'any non-negated rule hit =>1, else0; workforce-only context with no explicit consumer problem=>0','training':'none; fixed linguistic patterns before initial dev evaluation','known_limits':['not a sentiment classifier','no coreference or reliable sarcasm/brand-owner resolution','neutral ingredient/flavour descriptions and employee reports may be confused','no parameters chosen from held-out test; developer has seen training/dev annotation during review']}


def predict(text):
 text=re.sub(r'\[[^\[\]\n]{1,25}R\]','',text)
 if re.search(WORK_ONLY,text) and not re.search(CONSUMER_PROBLEM,text):
  return {'prediction':'0','matched_rules':'','matched_evidence':'','suppressed_evidence':'workforce_context_without_explicit_consumer_problem'}
 hits=[];suppressed=[]
 for key,pattern in RULES:
  for m in re.finditer(pattern,text):
   before=text[max(0,m.start()-6):m.start()]
   if re.search(NEGATION,before):suppressed.append(key+':'+m.group());continue
   hits.append((key,m.group()))
 return {'prediction':'1' if hits else '0','matched_rules':'|'.join(dict.fromkeys(k for k,_ in hits)),'matched_evidence':'|'.join(dict.fromkeys(t for _,t in hits)),'suppressed_evidence':'|'.join(suppressed)}
