import tempfile, sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import studio90_store as base,studio100_store as store
with tempfile.TemporaryDirectory() as d:
 base.DATA=Path(d)
 rows=[{'id':str(i),'en':'person walking slowly','ru':'Walking','cat':'Действия'} for i in range(53712)]
 t=time.monotonic();s=store.call('/library/start',{'count':len(rows),'state':{'scene':'test'}})['id']
 for i in range(0,len(rows),100):store.call('/library/add',{'id':s,'pack':'test','rows':rows[i:i+100]})
 assert store.call('/library/finish',{'id':s})['count']==len(rows)
 print('53712 rows persisted',round(time.monotonic()-t,2),'sec')
 s2=store.call('/library/start',{'count':2,'state':{}})['id'];store.call('/library/add',{'id':s2,'pack':'test','rows':rows[:1]})
 try:store.call('/library/finish',{'id':s2});raise AssertionError('incomplete accepted')
 except ValueError:pass
 assert store.call('/library/status',{})['id']==s
 assert store.call('/library/read',{'id':s,'offset':53700})['rows'].__len__()==12
 store.call('/library/ru-set',{'id':'1','text':'test','value':'тест'})
 assert store.call('/library/ru-get',{'pairs':[['1','test'],['2','test']]})['values']=={'1':'тест'}
 assert not store.call('/library/ru-get',{'pairs':[['1','modified']]})['values']
 print('Interrupted backup preserves previous copy; translation invalidation OK')
