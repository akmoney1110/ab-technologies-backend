import json,sys,tempfile,pathlib
from playwright.sync_api import sync_playwright
p=json.load(sys.stdin)
with tempfile.TemporaryDirectory() as d:
    root=pathlib.Path(d)
    for name,key in [('index.html','html'),('style.css','css'),('script.js','javascript')]:
        (root/name).write_text(p[key])
    with sync_playwright() as pw:
        browser=pw.chromium.launch(args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1000,'height':800})
        page.set_default_timeout(1500)
        page.route('**/*',lambda r: r.continue_() if r.request.url.startswith(root.as_uri()+'/') else r.abort())
        page.goto((root/'index.html').as_uri(),wait_until='domcontentloaded',timeout=3000)
        checks=[]
        def check(fn):
            try: checks.append(bool(fn()))
            except Exception: checks.append(False)
        check(lambda: page.title()=='Student Registration' and page.locator('h1').inner_text()=='Student Registration')
        check(lambda: page.locator('form #name').count()==1 and page.locator('form #email[type=email]').count()==1 and page.locator('form #course option').count()>=3 and all(page.locator('#'+x+'[required]').count()==1 for x in ['name','email','course']) and page.locator('form button[type=submit]').count()==1 and all(page.locator('label[for='+x+']').count()==1 for x in ['name','email','course']))
        check(lambda: page.locator('form').evaluate('(e)=>parseFloat(getComputedStyle(e).paddingTop)>=16 && parseFloat(getComputedStyle(e).borderRadius)>=8 && e.getBoundingClientRect().width<=600'))
        page.set_viewport_size({'width':360,'height':800})
        check(lambda: page.evaluate('document.documentElement.scrollWidth <= innerWidth') and page.locator('form').bounding_box()['width']<=360)
        def behavior():
            page.locator('form button[type=submit]').click();
            if page.locator('#message').inner_text().strip()=='Registration successful':return False
            page.locator('#name').fill('Ada');page.locator('#email').fill('ada@example.com');page.locator('#course').select_option(index=1);page.locator('form button[type=submit]').click();return page.locator('#message').inner_text().strip()=='Registration successful' and page.url.endswith('index.html')
        check(behavior)
        print(json.dumps({'checks':checks}))
        browser.close()
