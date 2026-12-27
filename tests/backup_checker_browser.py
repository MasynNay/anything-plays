from playwright.sync_api import sync_playwright
import shutil
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from anything_plays import save_recovery as rec
server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory='site'))
Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p, TemporaryDirectory() as tmp:
    root=Path(tmp)
    game=root/'sample.gb'
    game.write_bytes(b'Example synthetic game')
    packet=root/'correct.apsave'
    save=game.with_suffix('.sav')
    save.write_bytes(b'\x23'*8192)
    with patch.object(rec,'_paths',return_value={'adjacent':save}),patch.object(rec,'private_candidate_scope',return_value=None):
        rec.create_backup(game,"gb","adjacent",packet)
    b=p.chromium.launch(executable_path=shutil.which('google-chrome') or shutil.which('chromium'))
    for width,height in [(1280,880),(375,812),(320,800)]:
        errors=[]; network=[]
        page=b.new_page(viewport={'width':width,'height':height})
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto('http://127.0.0.1:%d/backups.html'%server.server_port)
        page.wait_for_load_state('networkidle')
        page.on('request',lambda r:network.append(r.url))
        page.click('#demo')
        page.wait_for_selector('#results li',timeout=4000)
        assert '3 passed · 1 failed' in page.inner_text('#status')
        assert page.inner_text('#summary')=='2 game matches · 1 identical set'
        assert 'Checksum mismatch' in page.inner_text('#list')
        for key,count in [('match',2),('same',2),('errors',1),('other',1)]:
            page.select_option('#filter',key)
            assert page.locator('#list li').count()==count
        page.set_input_files('#packets',str(packet))
        page.wait_for_selector('#results li')
        assert page.inner_text('#summary')=='0 identical sets'
        assert 'Checksum OK' in page.inner_text('#list')
        page.set_input_files('#rom',str(game))
        page.wait_for_selector('#results li')
        assert 'Game matches' in page.inner_text('#list')
        page.click('#remove')
        page.wait_for_selector('#results li')
        assert 'Checksum OK' in page.inner_text('#list')
        page.set_input_files('#packets',{'name':'<svg onload=alert(123)>aaaaaa'+('b'*190)+'.apsave','mimeType':'application/octet-stream','buffer':packet.read_bytes()})
        page.wait_for_selector('#results li')
        assert not page.locator('#list svg').count()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.click('#clear')
        assert not page.locator('#results').is_visible()
        page.evaluate('''() => {
          const transfer = new DataTransfer();
          transfer.items.add(new File(['broken'], 'sample.apsave'));
          document.querySelector('#drop').dispatchEvent(new DragEvent('drop', {dataTransfer:transfer}));
        }''')
        page.wait_for_selector('#results li')
        assert 'Unknown format' in page.inner_text('#list')
        page.evaluate("() => {document.querySelector('#demo').click();document.querySelector('#clear').click();}")
        page.wait_for_timeout(150)
        assert page.inner_text('#status') == 'Files cleared.'
        assert not page.locator('#results').is_visible()
        assert not errors and not network,(errors,network)
        print(width,"passed. No network activity with user files.")
        page.close()
    b.close()
server.shutdown()
