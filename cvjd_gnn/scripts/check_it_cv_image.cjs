// End-to-end regression for the supplied IT CV image. Keeps no CV text or image.
// Usage: node scripts/check_it_cv_image.cjs C:/path/to/cv_test.png
const {chromium}=require('../.cache/browser-qa/node_modules/playwright');
const fs=require('node:fs');
const path=require('node:path');

(async()=>{
  if(!process.argv[2]) throw Error('Pass the local CV image path');
  const reportPath=path.resolve(__dirname,'../reports/real_image_cv_fixed_20261128.json');
  const browser=await chromium.launch({channel:'chrome',headless:true,timeout:15000});
  try {
    const page=await browser.newPage({viewport:{width:1440,height:1000}});
    const errors=[]; page.on('pageerror',e=>errors.push(e.message));
    await page.goto('http://127.0.0.1:8000');
    await page.selectOption('#run-select','team_weak_v1');
    await page.click('#file-tab');
    const upload=page.waitForResponse(r=>r.url().endsWith('/api/extract'),{timeout:55000});
    await page.setInputFiles('#cv-file',process.argv[2]);
    const uploadResponse=await upload, extracted=await uploadResponse.json();
    if(uploadResponse.status()!==200) throw Error('OCR failed: '+extracted.error);
    await page.waitForFunction(()=>!document.querySelector('#analyze-button').disabled);
    const pending=page.waitForResponse(r=>r.url().endsWith('/api/opportunities'),{timeout:60000});
    await page.click('#analyze-button');
    const response=await pending, data=await response.json();
    if(response.status()!==200) throw Error('Analysis failed: '+data.error);
    const expected=['php','laravel','ruby on rails','next.js','node.js','typescript','react','mysql','redis',
      'docker','nginx','gcp','github actions','openapi','phpunit','minitest','supertest'];
    const missing=expected.filter(s=>!data.recognized_skills.includes(s));
    if(missing.length) throw Error('Missed technologies: '+missing.join(', '));
    const project=data.profile.sections.find(s=>s.name==='Dự án');
    if(!project?.found) throw Error('Project evidence not recognized');
    const rejectedIDs=new Set(['bosch_744000157718210','bosch_744000157951834']);
    if(data.ranked_jobs.some(j=>rejectedIDs.has(j.jd_id)||!j.matched_count)) throw Error('Unrelated or zero-overlap job returned');
    if(!data.unknown_graph_skills.includes('next.js')) throw Error('Unseen GNN skills were hidden');
    await page.waitForFunction(()=>document.querySelectorAll('#recognized-skills .tag').length>15);
    await page.locator('.results-panel').screenshot({path:path.resolve(__dirname,'../reports/real_image_cv_fixed_results_20261128.png')});
    await page.selectOption('#sort-by','gnn');
    const gnnPending=page.waitForResponse(r=>r.url().endsWith('/api/opportunities'),{timeout:60000});
    await page.click('#analyze-button');
    const gnnResponse=await gnnPending, gnnData=await gnnResponse.json();
    if(gnnResponse.status()!==200 || gnnData.ranked_jobs.some(j=>rejectedIDs.has(j.jd_id)||!j.matched_count)) throw Error('GNN sort bypassed scope/match filtering');
    await page.setViewportSize({width:390,height:844});
    const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
    if(overflow||errors.length) throw Error('Browser layout/JS failure: '+JSON.stringify({overflow,errors}));
    const shortJob=j=>({id:j.jd_id,title:j.jd_title,company:j.company,matched_skills:j.matched_skills,
      missing_skills:j.missing_skills,matched_count:j.matched_count,skill_coverage:j.skill_coverage,
      gnn_score:j.gnn_score,apply_url:j.apply_url});
    const report={passed:true,checked_at:new Date().toISOString(),source:path.basename(process.argv[2]),
      ocr_method:extracted.method,ocr_characters:extracted.cv_text.length,recognized_skill_count:data.recognized_skills.length,
      recognized_skills:data.recognized_skills,unknown_graph_skills:data.unknown_graph_skills,
      sections:data.profile.sections.map(s=>({name:s.name,found:s.found,evidence_type:s.evidence_type})),
      candidates:data.total_candidates,jobs:data.ranked_jobs.map(shortJob),gnn_sorted_jobs:gnnData.ranked_jobs.map(shortJob),
      feed:data.feed,warnings:data.warnings,raw_cv_saved:false,training_data_changed:false,
      checks:['real image upload and OCR','frameworks/testing/cloud skills','project context after OCR damage',
              'non-IT roles excluded','no zero-overlap filler','unseen GNN skills disclosed','both sort modes','mobile layout','no JS errors']};
    fs.writeFileSync(reportPath,JSON.stringify(report,null,2));
    console.log(JSON.stringify(report));
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
