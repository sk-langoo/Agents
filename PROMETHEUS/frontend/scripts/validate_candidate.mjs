import {readFile} from 'node:fs/promises';
import {browserEngine, launchOptions} from './browser_config.mjs';
const [url, kind] = process.argv.slice(2);
const checks=[];
function check(name, pass, detail=''){checks.push({name,passed:!!pass,detail:String(detail).slice(0,500)});if(!pass)throw Error(name+': '+detail)}
const browser=await browserEngine().launch(launchOptions());
let page; const consoleErrors=[]; const failedRequests=[];
try {
 const context=await browser.newContext({acceptDownloads:true}); page=await context.newPage();
 page.on('console', message=>{if(message.type()==='error')consoleErrors.push(message.text())});
 page.on('requestfailed', request=>failedRequests.push(`${request.method()} ${request.url()} ${request.failure()?.errorText||''}`));
 page.setDefaultTimeout(10000);
 await page.goto(url,{waitUntil:'domcontentloaded'});
 const runRow=page.locator('.runrow').first();
 await runRow.waitFor({state:'visible'});
 await runRow.click();
 const launchButton=page.getByRole('button',{name:'Launch application'});
 await launchButton.waitFor({state:'visible'});
 const sampleResponse=page.waitForResponse(response=>response.url().includes('/sample'),{timeout:10000}).catch(error=>({status:()=>0,url:()=>'',error:String(error)}));
 await launchButton.click();
 const sample=await sampleResponse;
 if (sample.error) throw Error(`sample endpoint did not respond: ${sample.error}`);
 if (sample.status && sample.status()!==200) throw Error(`sample endpoint returned HTTP ${sample.status()} at ${sample.url()}`);
 await Promise.race([
  page.locator('.datasection').first().waitFor({state:'visible'}),
  page.locator('.error').waitFor({state:'visible'})
 ]).catch(()=>{});
 const candidateBadge=page.locator('.badge').filter({hasText:'CANDIDATE VALIDATION'});
 check('candidate renderer opened',await candidateBadge.isVisible() && await page.locator('.datasection').first().isVisible(),`url=${page.url()} title=${await page.title()} body=${(await page.locator('body').innerText()).slice(0,800)} console=${consoleErrors.join(' | ')} requests=${failedRequests.join(' | ')}`);
 const section=name=>page.locator('.datasection').filter({has:page.getByRole('heading',{name,exact:true})});
 async function cell(group,field){const s=section(group);const headers=await s.locator('th').allTextContents();const index=headers.indexOf(field.replaceAll('_',' '));check('input column '+group+'.'+field,index>=0);return s.locator('tbody tr').first().locator('input').nth(index)}
 async function result(){await page.getByText('Decision-ready exceptions').waitFor();return await page.locator('.panel.tablewrap table').last().evaluate(t=>{let h=[...t.querySelectorAll('thead th')].map(x=>x.textContent.trim().replaceAll(' ','_'));let r=[...t.querySelectorAll('tbody tr:first-child td')].map(x=>x.textContent.trim());return Object.fromEntries(h.map((x,i)=>[x,r[i]]))})}
 const button=page.getByRole('button',{name:kind==='capacity'?'Calculate capacity':'Run reconciliation'});
 const scenarios={
  supplier_reconciliation:{group:'commitments',other:'requirements',field:'committed_delivery_date',change:'2027-02-03',initial:['initial allocation','LATE','on_time_quantity',400],updated:['updated allocation','LATE','on_time_quantity',150],exportValue:'2027-02-03'},
  capacity:{group:'capacities',other:'workloads',field:'planned_downtime_hours',change:'0',initial:['initial bottleneck','OVERLOADED','overload_hours',20],updated:['updated bottleneck','ON_TRACK','overload_hours',0],exportValue:'0'},
  inventory:{group:'inventory',other:'requirements',field:'available_quantity',change:'120',initial:['initial inventory shortage','SHORTAGE','shortage_quantity',20],updated:['updated inventory allocation','ON_TRACK','shortage_quantity',0],exportValue:'100'},
  quality:{group:'inspections',other:'inspections',field:'defective_quantity',change:'0',initial:['initial quality review','REVIEW','defect_rate_percent',5],updated:['updated quality result','ON_TRACK','defect_rate_percent',0],exportValue:'0'},
  purchase_order:{group:'receipts',other:'orders',field:'received_quantity',change:'100',initial:['initial overdue order','OVERDUE','outstanding_quantity',40],updated:['updated order receipt','ON_TRACK','outstanding_quantity',0],exportValue:'100'}
 };
 const scenario=scenarios[kind];if(!scenario)throw Error('Unsupported interaction scenario');
 check('required input datasets visible',await section(scenario.other).isVisible() && await section(scenario.group).isVisible());
 await button.click();let before=await result();
 const assertResult=(spec,row)=>check(spec[0],row.status===spec[1]&&Number(row[spec[2]])===spec[3],JSON.stringify(row));
 assertResult(scenario.initial,before);
 const input=await cell(scenario.group,scenario.field);await input.fill(scenario.change);
 check('changed input invalidates old results',await page.getByText('Decision-ready exceptions').count()===0);
 await button.click();let after=await result();assertResult(scenario.updated,after);
 const [download]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'Export CSV'}).click()]);
 const contents=await readFile(await download.path(),'utf8');
 const lines=contents.split(/\r?\n/);const parse=line=>[...line.matchAll(/(?:^|,)"((?:[^"]|"")*)"/g)].map(x=>x[1].replaceAll('""','"'));
 const headers=parse(lines[0]||''), exported=parse(lines[1]||'');
 const exportedStatus=exported[headers.indexOf('status')], exportedValue=exported[headers.indexOf(scenario.updated[2])];
 check('export reflects current execution',exportedStatus===after.status&&exportedValue===String(after[scenario.updated[2]]),contents);
 await input.fill('-1');await button.click();await page.locator('.error').waitFor();
 check('invalid input displays error and no result',await page.locator('.error').isVisible() && await page.getByText('Decision-ready exceptions').count()===0,await page.locator('.error').innerText());
 await input.fill('');await button.click();await page.locator('.error').waitFor();
 check('missing input displays error and no result',await page.locator('.error').isVisible() && await page.getByText('Decision-ready exceptions').count()===0,await page.locator('.error').innerText());
 const unauthorized=await page.request.get(new URL('/api/runs/not-the-candidate/sample',url).toString());check('unrelated candidate inaccessible',unauthorized.status()===404);
 console.log(JSON.stringify({passed:true,checks}));await context.close();
} catch(e){console.log(JSON.stringify({passed:false,checks,error:String(e),url:typeof page!=='undefined'?page.url():'',consoleErrors,failedRequests}));process.exitCode=1}
finally{await browser.close()}
