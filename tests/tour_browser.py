"""Local browser acceptance: python tests/tour_browser.py (requires Playwright/Chrome)."""
import os,socket,subprocess,sys,tempfile,time,urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(os.environ.get('CHATIFY_TEST_ROOT',str(Path(__file__).resolve().parents[1])))
def run():
    sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close()
    with tempfile.TemporaryDirectory() as folder:
        proc=subprocess.Popen([sys.executable,'-m','chatify','start','--directory',folder+'/workspace','--port',str(port),'--no-browser'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        url='http://127.0.0.1:'+str(port)
        try:
            for _ in range(100):
                try:urllib.request.urlopen(url+'/api/health').close();break
                except OSError:time.sleep(.1)
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=os.environ.get('CHROME_EXECUTABLE','/usr/bin/google-chrome'),headless=True,args=['--no-sandbox'])
                page=browser.new_page(viewport={'width':1280,'height':980});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                def bounds():
                    # One frame-local snapshot: locate() can reposition on rAF between
                    # separate browser round trips. Compare simultaneous geometry.
                    geometry=page.evaluate("""() => ({width:innerWidth,height:innerHeight,overflow:document.documentElement.scrollWidth,
                        dialog:document.querySelector('.cc-tour').getBoundingClientRect().toJSON(),
                        buttons:['.cc-tour-skip','.cc-tour-next'].map(s=>document.querySelector(s).getBoundingClientRect().toJSON())})""")
                    assert geometry['overflow']<=geometry['width']+1
                    r=geometry['dialog'];assert r['x']>=0 and r['y']>=0 and r['right']<=geometry['width']+1 and r['bottom']<=geometry['height']+1
                    for b in geometry['buttons']:
                        assert b['y']>=r['y'] and b['bottom']<=r['bottom']+1
                page.goto(url);page.wait_for_selector('.cc-tour');bounds();assert page.locator('.cc-tour-label').text_content()=='Quick tour'
                page.locator('.cc-tour-skip').click();assert page.evaluate('localStorage.getItem("cc_tour")')=='1'
                page.reload();page.wait_for_selector('#q');assert page.locator('.cc-tour').count()==0
                page.locator('#chatGuide').click();page.wait_for_selector('.cc-tour');page.locator('.cc-tour-next').click();assert page.locator('.cc-tour h2').inner_text()=='Choose answer depth';page.locator('.cc-tour-back').click();page.keyboard.press('Escape');assert page.locator('.cc-tour').count()==0
                page.goto(url+'/settings.html');page.wait_for_selector('#configGuide');page.wait_for_timeout(400);assert page.locator('.cc-tour').count()==0  # one auto-opening tour max: the chat tour only
                page.locator('#configGuide').click();page.wait_for_selector('.cc-tour');bounds();assert page.locator('.cc-tour-label').text_content()=='Configuration guide'
                initial=page.evaluate('localStorage.getItem("cc_cfg_mode_v2")');page.wait_for_timeout(450);page.screenshot(path='/tmp/tour-config-desktop.png')
                assert page.locator('.cc-tour h2').inner_text()=='Describe your app'
                for i in range(13):
                    assert page.locator('.cc-tour-count').inner_text()==f'{i+1} / 13';bounds()
                    page.locator('.cc-tour-next').click()
                assert page.locator('.cc-tour').count()==0;assert page.evaluate('localStorage.getItem("cc_cfg_mode_v2")')==initial
                page.reload();page.wait_for_selector('#configGuide');page.wait_for_timeout(400);assert page.locator('.cc-tour').count()==0
                def replay_config():
                    if not page.locator('#configGuide').is_visible():
                        page.locator('.product-nav-toggle').click()
                    page.locator('#configGuide').click()
                for width,height in [(390,844),(320,568),(820,980),(1280,540)]:
                    page.set_viewport_size({'width':width,'height':height});replay_config();page.wait_for_selector('.cc-tour')
                    for i in range(13):
                        bounds()
                        if width==390 and i==5:page.wait_for_timeout(450);page.screenshot(path='/tmp/tour-config-mobile.png')
                        page.locator('.cc-tour-next').click()
                page.emulate_media(reduced_motion='reduce');page.locator('#configGuide').click();assert page.locator('.cc-tour').evaluate('(e)=>e.getAnimations().length')==0
                page.keyboard.press('ArrowRight');assert page.locator('.cc-tour-count').inner_text()=='2 / 13';page.keyboard.press('ArrowLeft');assert page.locator('.cc-tour-count').inner_text()=='1 / 13'
                page.locator('.cc-tour-skip').click();assert page.locator('#configGuide').evaluate('(e)=>e===document.activeElement')
                page.set_viewport_size({'width':1024,'height':664});page.goto(url);page.wait_for_selector('#chatGuide');page.route('**/api/config',lambda route:route.fulfill(json={'configuration_readonly':True}));page.locator('#chatGuide').click();page.wait_for_selector('.cc-tour')
                next_step=page.locator('.cc-tour-next')
                for _ in range(5):next_step.click()
                assert page.locator('.cc-tour h2').inner_text()=='Bring a document'
                page.locator('#scopeBtn').evaluate("e=>e.style.setProperty('display','none','important')");next_step.click()
                assert page.locator('.cc-tour h2').inner_text()=='Choose source scope';assert 'composer ellipsis' in page.locator('.cc-tour-content').inner_text()
                def highlight_matches(selector):
                    target=page.locator(selector).bounding_box();glow=page.locator('.cc-tour-focus').bounding_box()
                    assert target and glow and glow['width']>0 and abs(glow['x']-target['x'])<2,(selector,target,glow)
                highlight_matches('#toolsToggle')
                for _ in range(4):next_step.click()
                assert page.locator('.cc-tour h2').inner_text()=='Export useful work'
                page.add_style_tag(content='a[href$="/run-locally.html"]{display:none!important}#navToggle{display:inline-flex!important}')
                next_step.click();assert page.locator('.cc-tour h2').inner_text()=='Run your own app';highlight_matches('#navToggle')
                page.locator('.cc-tour-skip').click()
                page.goto(url+'/settings.html');page.wait_for_selector('#configGuide');page.evaluate('localStorage.removeItem("cc_cfg_tour_v1")');page.reload();page.wait_for_selector('#configGuide');page.wait_for_timeout(400);assert page.locator('.cc-tour').count()==0;page.reload();page.wait_for_selector('#configGuide');page.wait_for_timeout(400);assert page.locator('.cc-tour').count()==0
                page.goto(url+'/?preview=1');page.wait_for_selector('#q',state='attached');assert page.locator('.cc-tour').count()==0
                assert not errors,errors;print('PASS: independent first-open flags, Skip both guides, thirteen config steps, replay, Back, Escape/arrows/focus, reduced motion, 4 viewport sizes, no setting changes, no preview guide, no JS errors');browser.close()
        finally:proc.terminate();proc.wait()
if __name__=='__main__':run()
