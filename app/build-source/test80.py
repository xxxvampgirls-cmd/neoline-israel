from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from pathlib import Path
import base64,json
root=Path(__file__).resolve().parent.parent
s=BeautifulSoup((root/'studio.html').read_text(),'html.parser');scripts=[x['src'] for x in s.select('script[src]')];css=[x['href'] for x in s.select('link[rel=stylesheet]')]
for x in s.select('script[src], link[rel=stylesheet]'):x.decompose()
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);pg=b.new_page(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];pg.on('pageerror',lambda e:errors.append(str(e)));pg.set_content(str(s));pg.evaluate("Object.defineProperty(window,'localStorage',{value:{getItem:()=>JSON.stringify({welcomed:true}),setItem:()=>{}}})")
 for f in css:pg.add_style_tag(content=(root/f).read_text())
 for f in scripts:
  print('load',f);pg.add_script_tag(content=(root/f).read_text())
 pg.wait_for_timeout(100);print('errors',errors);assert not errors
 print('bank',pg.evaluate('bank().length'));pg.evaluate('setCategory("Действия")');pg.locator('#group80').select_option(label='Ходьба и бег');print('walk',pg.evaluate('pdLibraryRows().length'));assert pg.evaluate('pdLibraryRows().length')>0
 pg.evaluate('setCategory("Все")');pg.locator('#search').fill('походка');pg.wait_for_timeout(350);print('ru search',pg.evaluate('pdLibraryRows().length'));assert pg.evaluate('pdLibraryRows().length')>0
 pg.evaluate('state.scene="A woman in a studio";state.selected=["1-1","0-1"];updateSide()');print('prompt',pg.locator('#out').input_value());assert 'Camera movement:' in pg.locator('#out').input_value()
 pg.evaluate('setView("pose")');pg.wait_for_timeout(450);assert pg.locator('#poseCanvas').is_visible();pg.locator('.viewport71 button').last.click();pg.wait_for_timeout(200);print('focus',pg.evaluate('state.pose6?.focus80'));assert not errors
 pg.locator('.tabs71 button').nth(4).click();pg.locator('#addProp7').click();pg.wait_for_timeout(200);print('props',pg.evaluate('state.pose6.props.length'));assert pg.evaluate('state.pose6.props.length')>0
 pg.locator('.viewport71 button').last.click();pg.wait_for_timeout(100);print('focus prop',pg.evaluate('state.pose6.focus80'));assert len(pg.evaluate('state.pose6.focus80'))==3
 pg.screenshot(path=str(root/'test_studio.png'));pg.evaluate('setCategory("Все")');pg.screenshot(path=str(root/'test_library.png'))
 # 53k synthetic records, timing pure in-memory indexing/search (not Windows disk or real user data)
 print(pg.evaluate('''()=>{let a=Array.from({length:53000},(_,i)=>({id:'test-'+i,cat:'Действия',ru:'Test '+i,en:i%3?'person walking slowly':'person running quickly'}));let t=performance.now();PACKS.set('test-only',a);invalidate();let n=bank().length,build=performance.now()-t;category='Действия';$('search').value='походка';t=performance.now();let count=pdLibraryRows().length;let search=performance.now()-t;let before=bank();state.scene='modified';save();return {n,build,search,count,reused:before===bank()}}'''))
 print('final errors',errors);assert not errors;b.close()
