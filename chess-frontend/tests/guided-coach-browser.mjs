import { createRequire } from 'node:module';
import assert from 'node:assert/strict';
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || 'playwright');
const browser = await chromium.launch({ headless: true, channel: 'msedge' });
try {
  for (const color of ['white', 'black']) {
    const page = await browser.newPage({viewport:{width:1440,height:1000}});
    const errors=[]; page.on('pageerror', e=>errors.push(e.message));
    await page.route('**/api/improve/**', async route => {
      const response = await route.fetch({url:route.request().url().replace('127.0.0.1:8000','127.0.0.1:8011')});
      await route.fulfill({response});
    });
    await page.addInitScript(({color}) => {
      localStorage.setItem('aura_user_id','coach-'+color);
      sessionStorage.setItem('improve:coach-'+color,'coach-'+color);
    }, {color});
    await page.goto('http://127.0.0.1:5174/#improve');
    await page.getByRole('button',{name:'Watch a worked example'}).click();
    await page.getByRole('button',{name:'Reset the board — let me try'}).waitFor();
    const session = await (await page.request.get('http://127.0.0.1:8011/api/improve/sessions/coach-'+color,{headers:{'X-User-Id':'coach-'+color}})).json();
    const solution=session.exercise.coaching.demo_move;
    assert.notEqual(session.exercise.fen,session.exercise.coaching.preview_fen);
    if(await page.getByRole('button',{name:'Watch the opponent’s reply'}).count()) {
      await page.getByRole('button',{name:'Watch the opponent’s reply'}).click();
      await page.getByText(/The opponent’s best reply:/).first().waitFor();
    }
    await page.getByRole('button',{name:'Reset the board — let me try'}).click();
    await page.getByLabel('Or type a move').fill(color==='white' ? 'e5g4' : 'e4g5');
    await page.getByRole('button',{name:'Play',exact:true}).click();
    await page.getByRole('heading',{name:'What were you expecting after this move?'}).waitFor();
    await page.reload();
    await page.getByRole('heading',{name:'What were you expecting after this move?'}).waitFor();
    if(color==='white') {
      await page.getByLabel('Or explain what you hoped would happen').fill('I wanted to attack the rook on d8');
      await page.getByRole('button',{name:'Discuss my idea'}).click();
      await page.getByText(/does not attack d8/).first().waitFor();
    } else await page.getByRole('button',{name:'I was not sure',exact:true}).click();
    await page.getByRole('button',{name:'Return the piece and try again'}).waitFor();
    await page.locator('.improve-workspace').scrollIntoViewIfNeeded();
    await page.screenshot({path:`../backend/scratch/guided-reflection-${color}.png`});
    await page.getByRole('button',{name:'Return the piece and try again'}).click();
    await page.getByRole('button',{name:'How this piece moves',exact:true}).click();
    await page.getByRole('heading',{name:/Which square does the knight/}).waitFor();
    await page.locator('.improve-board canvas').scrollIntoViewIfNeeded();
    const point = await page.evaluate(async ({square,color}) => {
      const THREE = await import('/node_modules/.vite/deps/three.js');
      const rect=document.querySelector('.improve-board canvas').getBoundingClientRect();
      const camera=new THREE.PerspectiveCamera(48,rect.width/rect.height,.1,2000);
      camera.position.set(0,10,10);camera.lookAt(0,0,0);camera.updateMatrixWorld();
      const sign=color==='black' ? -1 : 1;
      const p=new THREE.Vector3((square.charCodeAt(0)-97-3.5)*sign,.06,(3.5-(Number(square[1])-1))*sign).project(camera);
      return {x:rect.left+(p.x+1)*rect.width/2,y:rect.top+(1-p.y)*rect.height/2};
    }, {square:solution.to,color});
    await page.mouse.click(point.x,point.y);
    await page.getByRole('button',{name:'Back to the mission'}).waitFor();
    await page.reload();
    await page.getByRole('button',{name:'Back to the mission'}).click();
    await page.getByLabel('Or type a move').fill(solution.from+solution.to);
    await page.getByRole('button',{name:'Play',exact:true}).click();
    await page.getByText('SOLUTION REVIEWED',{exact:true}).waitFor();
    await page.getByRole('button',{name:'Practice another position →'}).click();
    await page.getByRole('button',{name:'Show me how to start',exact:true}).waitFor({timeout:40000});
    assert.equal(await page.getByRole('button',{name:'Watch a worked example'}).count(),0);
    await page.getByRole('button',{name:'Show me how to start',exact:true}).click();
    await page.getByRole('button',{name:'Next clue',exact:true}).waitFor();
    if(color==='black') {
      await page.setViewportSize({width:390,height:844});
      await page.locator('.guided-coach').scrollIntoViewIfNeeded();
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
      await page.screenshot({path:'../backend/scratch/guided-coach-mobile.png'});
    }
    assert.deepEqual(errors,[]);
    console.log('PASS '+color+': demo, reflection/reload, grounded response, basics, replay, fresh practice');
    await page.close();
  }
} finally { await browser.close(); }
