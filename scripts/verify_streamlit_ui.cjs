const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const { chromium } = require(process.env.CM_PLAYWRIGHT || "playwright-core");

const root = path.resolve(__dirname, "..");
const output = path.join(root, "artifacts", "final-ui", "after");
const python = process.env.CM_PYTHON || path.join(root, ".venv", "Scripts", "python.exe");
const origin = "http://127.0.0.1:" + (process.env.CM_UI_PORT || "8526");

function fixture(language) {
    const script = "import base64,json,sys; from scripts.recommendation_demo import resume; " +
        "data,name=resume(sys.argv[1]); print(json.dumps([name,base64.b64encode(data).decode()]))";
    const [name, encoded] = JSON.parse(execFileSync(python, ["-B", "-c", script, language], {cwd:root}));
    return {name, mimeType:language === "en" ? "application/pdf" :
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        buffer:Buffer.from(encoded, "base64")};
}

async function verifySecondSession(browser, firstMain, firstSide, errors) {
    const second = await browser.newContext({viewport:{width:1440,height:1000}});
    const page = await second.newPage();
    page.on("pageerror", e=>errors.push(e.message));
    await second.route(/^https?:/,route=>{
        if(new URL(route.request().url()).origin===origin) return route.continue();
        errors.push("Unexpected external browser request");
        return route.abort();
    });
    const main=page.locator('[data-testid="stMain"]');
    const side=page.getByRole("region",{name:"Sidebar"});
    const btn=name=>main.getByRole("button",{name,exact:true});
    const edit=key=>main.locator('[class*="st-key-edit_"][class*="_'+key+'"]').first();
    const open=async title=>{
        await side.getByRole("radiogroup").getByText(title,{exact:true}).click();
        await main.getByRole("heading",{name:title,exact:true}).first().waitFor();
    };
    const pick=async(input,value,search=false)=>{
        await input.click();
        if (search) await input.fill(value);
        await page.getByRole("option",{name:value,exact:true}).click();
        await page.keyboard.press("Escape");
    };
    try {
        await page.goto(origin);
        await btn("Explore offline demo").press("Enter");
        await main.getByRole("heading",{name:"Resume analysis",exact:true}).waitFor();
        await pick(side.getByRole("combobox",{name:"Language / Dil"}),"Türkçe");
        await main.getByRole("heading",{name:"CV analizi",exact:true}).waitFor();
        const upload=main.locator('input[type="file"]');
        await upload.setInputFiles({...fixture("tr"),name:"Cedar-demo.docx"});
        await main.getByText("Cedar-demo.docx",{exact:true}).first().waitFor();
        await btn("CV’yi analiz et").click();
        await btn("Beceriler ve profil").click();
        await pick(edit("accepted").getByRole("combobox"),"SQL");
        await btn("İş tercihleri").click();
        await pick(edit("roles").getByRole("combobox"),"Backend Geliştirici",true);
        await edit("top_k").locator("input").fill("1");
        await edit("top_k").locator("input").press("Enter");
        await btn("Tercihleri onayla").click();
        await main.getByText("Tercihler onaylandı",{exact:true}).waitFor();
        await btn("İş eşleşmeleri").click();
        await btn("Eşleşmeleri oluştur").click();
        await main.locator(".cm-job-title").first().waitFor({timeout:120000});
        assert.equal(await main.locator(".cm-job-title").count(),1);
        await main.getByText("Eşleşme ayrıntıları",{exact:true}).first().click();
        await main.getByText("Servis açıklaması · TR",{exact:true}).waitFor();
        await open("Beceri açığı analizi");
        await main.getByText("Değerlendirilebilen ilan",{exact:true}).waitFor();
        await open("Sistem durumu");
        await main.getByText("Etkin eşleştirme profili · legacy",{exact:true}).waitFor();
        await open("İş tercihleri");
        await edit("top_k").locator("input").fill("2");
        await edit("top_k").locator("input").press("Enter");
        await main.getByText(/Seçimlerin değişti/).waitFor();
        await btn("İş eşleşmeleri").waitFor({state:"hidden"});
        await btn("Tercihleri onayla").click();
        await main.getByText("Tercihler onaylandı",{exact:true}).waitFor();
        await btn("İş eşleşmeleri").click();
        await btn("Eşleşmeleri oluştur").click();
        await main.locator(".cm-job-title").nth(1).waitFor();
        if (process.env.CM_UI_CLOCK) {
            await firstSide.getByRole("radiogroup").getByText("Beceri açığı analizi",{exact:true}).click();
            await firstMain.getByText("Değerlendirilebilen ilan",{exact:true}).waitFor();
            const record=path.join(output,"../last-request.json");
            const prior=fs.statSync(record).mtimeMs;
            fs.writeFileSync(path.join(output,"../clock.txt"),"50400");
            await Promise.all([firstMain,main].map(region=>
                region.getByText(/Kayıtlı sıralama güncel değil/).waitFor({timeout:45000})));
            assert.equal(fs.statSync(record).mtimeMs,prior);
            assert.equal(await main.locator(".cm-job-title").count(),0);
            assert.equal(await firstMain.locator(".cm-bars").count(),0);
            await firstMain.getByRole("button",{name:"İş eşleşmeleri",exact:true}).click();
            await firstMain.getByRole("button",{name:"Eşleşmeleri oluştur",exact:true}).click();
            await firstMain.locator(".cm-job-title").nth(2).waitFor({timeout:120000});
            console.log("Two connected sessions discarded expired cards and gaps without inference");
        }
        await open("CV analizi");
        await main.getByText("Cedar-demo.docx",{exact:true}).last().waitFor();
        assert.ok(!(await main.innerText()).includes("Orchid-demo.pdf"));
        await firstSide.getByRole("radiogroup").getByText("CV analizi",{exact:true}).click();
        await firstMain.getByText("Orchid-demo.pdf",{exact:true}).last().waitFor();
        assert.ok(!(await firstMain.innerText()).includes("Cedar-demo.docx"));
        await upload.setInputFiles({name:"invalid.pdf",mimeType:"application/pdf",buffer:Buffer.from("invalid")});
        await btn("CV’yi analiz et").click();
        await main.getByText(/Belge okunamadı/).waitFor();
        await open("İş eşleşmeleri");
        assert.equal(await main.locator(".cm-job-title").count(),0);
        await side.getByRole("button",{name:"Aday verilerini temizle"}).click();
        await pick(side.getByRole("combobox",{name:"İlan kaynağı"}),"Çevrimdışı demo · test kodlayıcı");
        await page.reload();
        await main.getByRole("heading",{name:"CareerMatch AI",exact:true}).waitFor();
        await firstSide.getByRole("radiogroup").getByText("İş eşleşmeleri",{exact:true}).click();
        await firstMain.locator(".cm-job-title").nth(2).waitFor();
        console.log("Independent EN/TR E5 workflows, 3/1/2 results, replacement, reset and reload passed");
    } catch (err) {
        console.error("Second demo session",await main.locator("h1").allTextContents(),
            await main.getByRole("status").allTextContents());
        throw err;
    } finally {
        await second.close();
    }
}

async function verify() {
    fs.mkdirSync(output, {recursive:true});
    const browser = await chromium.launch({headless:true, executablePath:process.env.CM_CHROME});
    const page = await browser.newPage({viewport:{width:1440,height:1000}, reducedMotion:"reduce"});
    console.log("Chrome", browser.version());
    const main = page.locator('[data-testid="stMain"]');
    const side = page.getByRole("region", {name:"Sidebar"});
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    await page.route(/^https?:/, route => {
        if (new URL(route.request().url()).origin === origin) return route.continue();
        errors.push("Unexpected external browser request");
        return route.abort();
    });
    const heading = name => main.getByRole("heading",{name,exact:true}).first();
    const button = name => main.getByRole("button",{name,exact:true}).first();
    const edit = key => main.locator('[class*="st-key-edit_"][class*="_'+key+'"]').first();
    const found = s => main.getByText(s,{exact:true}).first();
    let currentLanguage = "en";

    async function settled(screen, title, evidence) {
        await main.locator(".st-key-screen_"+screen+"_"+currentLanguage).waitFor();
        await heading(title).waitFor();
        await evidence.waitFor({timeout:120000});
        await page.waitForFunction(() => {
            const busy = '[data-stale="true"],[data-testid="stSkeleton"],[data-testid="stSpinner"],[data-testid="stStatusWidget"]';
            return ![...document.querySelectorAll(busy)].some(el => el.checkVisibility() && el.getClientRects().length);
        }, null, {timeout:60000});
        assert.deepEqual(await main.locator("h1").allTextContents().then(xs=>xs.map(x=>x.trim())), [title]);
        if (screen !== "matches") assert.equal(await main.locator(".cm-job-title").count(),0);
        const selected = await side.getByRole("combobox",{name:"Language / Dil"}).inputValue();
        if (selected) assert.equal(selected,currentLanguage === "en" ? "English" : "Türkçe");
        await page.evaluate(()=>document.fonts.ready);
    }
    async function menuOpen() {
        const nav = side.getByRole("radiogroup");
        const exp = page.getByRole("button",{name:"Expand sidebar",exact:true});
        const deadline=Date.now()+15000;
        while (Date.now()<deadline) {
            const usable=await nav.evaluate(el=>{
                const r=el.getBoundingClientRect(), x=r.left+r.width/2, y=r.top+8;
                return x>0 && x<innerWidth && el.contains(document.elementFromPoint(x,y));
            }).catch(()=>false);
            if (usable) return;
            if (await exp.isVisible()) await exp.click({timeout:1000}).catch(()=>{});
            await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(resolve)));
        }
        throw new Error("Sidebar did not open within the viewport");
    }
    async function menuClose() {
        if (page.viewportSize().width > 800) return;
        const collapse = side.getByRole("button",{name:"Collapse sidebar",exact:true});
        if (await collapse.isVisible()) await collapse.click({timeout:1200}).catch(()=>{});
        await page.waitForFunction(()=>{
            const el=document.querySelector('[data-testid="stSidebar"]');
            return !el || !el.checkVisibility() || el.getBoundingClientRect().right<=1;
        });
    }
    async function nav(screen,title,evidence,label=title) {
        await menuOpen();
        const target=side.getByRole("radiogroup").getByText(label,{exact:true});
        try {
            await target.click({timeout:2200});
        } catch {
            await menuOpen();
            await target.click();
        }
        await settled(screen,title,evidence);
        await menuClose();
    }
    async function capture(name,screen,title,evidence,anchor=heading(title)) {
        await page.keyboard.press("Escape");
        await settled(screen,title,evidence);
        await page.getByRole("listbox").waitFor({state:"hidden"});
        await menuClose();
        await anchor.evaluate(el=>{
            el.scrollIntoView({block:"start",behavior:"instant"});
            document.querySelector('[data-testid="stMain"]').scrollBy({top:-78,behavior:"instant"});
        });
        await page.waitForFunction(el=>{
            const box=el.getBoundingClientRect();
            return box.bottom>60 && box.top<innerHeight-10 &&
                el.contains(document.elementFromPoint(box.left+Math.min(12,box.width/2),Math.max(62,box.top+box.height/2)));
        }, await anchor.elementHandle());
        let previous;
        const deadline = Date.now()+15000;
        while (Date.now()<deadline) {
            const current=await page.screenshot({animations:"disabled",caret:"hide"});
            if (previous?.equals(current)) {
                fs.writeFileSync(path.join(output,name+".png"),current);
                console.log(name, screen, currentLanguage, page.viewportSize().width);
                return;
            }
            previous=current;
            await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
        }
        throw new Error("Unstable screenshot: "+name);
    }
    async function inspectMenu(input) {
        await input.click();
        await input.press("ArrowDown");
        const option=page.getByRole("option").first();
        await option.waitFor();
        await page.waitForFunction(el=>{
            let opacity=1;
            for(let p=el;p;p=p.parentElement) opacity*=Number(getComputedStyle(p).opacity);
            return opacity===1 && el.checkVisibility();
        },await option.elementHandle());
        const colors=await option.evaluate(el=>{
            let rgb=null, opacity=1;
            for(let p=el;p;p=p.parentElement){
                const css=getComputedStyle(p);
                opacity*=Number(css.opacity);
                if(!rgb && /^rgb\(/.test(css.backgroundColor)) rgb=css.backgroundColor;
                if(p.getAttribute("data-baseweb")==="popover" || p.getAttribute("data-baseweb")==="popover-inner") break;
            }
            return {rgb,opacity,ink:getComputedStyle(el).color};
        });
        assert.ok(colors.rgb && colors.opacity>0.99,JSON.stringify(colors));
        assert.notEqual(colors.rgb,colors.ink);
        await option.hover();
        await input.press("ArrowDown");
        assert.equal(await input.evaluate(el=>el === document.activeElement),true);
        await input.press("Escape");
        await page.getByRole("listbox").waitFor({state:"hidden"});
        const luminance = rgb => rgb.match(/\d+/g).slice(0,3).map(Number)
            .map(x => x / 255).map(x => x <= 0.04045 ? x/12.92 : ((x+0.055)/1.055)**2.4)
            .reduce((sum,x,i) => sum + x*[0.2126,0.7152,0.0722][i],0);
        const levels = [luminance(colors.ink),luminance(colors.rgb)].sort((a,b)=>b-a);
        const contrast = (levels[0]+0.05)/(levels[1]+0.05);
        assert.ok(contrast >= 4.5);
        console.log("Dropdown contrast",contrast.toFixed(2),colors);
    }
    async function pick(input,value,search=false) {
        await input.click();
        if(search) await input.fill(value);
        await page.getByRole("option",{name:value,exact:true}).click();
        await page.keyboard.press("Escape");
    }
    async function fill(key,val) {
        const input=edit(key).locator("input").first();
        await input.fill(val);
        await input.press("Enter");
    }
    async function fit() {
        const dims=await main.evaluate(el=>[el.scrollWidth,el.clientWidth,document.documentElement.scrollWidth,innerWidth]);
        assert.ok(dims[0]<=dims[1]+1 && dims[2]<=dims[3]+1,"Horizontal overflow "+dims);
    }
    try {
        await page.goto(origin);
        await settled("overview","CareerMatch AI",button("Explore offline demo"));
        await side.getByRole("radio",{name:"System status"}).waitFor();
        await inspectMenu(side.getByRole("combobox",{name:"Language / Dil"}));
        await capture("01-overview","overview","CareerMatch AI",found("CV intelligence"));
        const caption = main.locator('[data-testid="stCaptionContainer"]').last();
        const opacity = await caption.evaluate(el=>Number(getComputedStyle(el).opacity));
        assert.ok(opacity>=0.85,"Caption contrast regression");
        console.log("Caption opacity",opacity);
        await button("Explore offline demo").click();
        const upload=main.locator('input[type="file"]');
        await upload.setInputFiles({name:"bad.pdf",mimeType:"application/pdf",buffer:Buffer.from("invalid")});
        await button("Analyze resume").click();
        await main.getByText("This document could not be read.",{exact:false}).waitFor();
        const scan = execFileSync(python, ["-B","-c",
            "import pymupdf as p,sys; d=p.open(); pg=d.new_page(); " +
            "im=p.Pixmap(p.csRGB,p.IRect(0,0,8,8),False); im.clear_with(200); " +
            "pg.insert_image(p.Rect(50,50,250,250),pixmap=im); sys.stdout.buffer.write(d.tobytes())"
        ],{cwd:root});
        await upload.setInputFiles({name:"scan.pdf",mimeType:"application/pdf",buffer:scan});
        await button("Analyze resume").click();
        await capture("13-ocr-warning","resume","Resume analysis",main.getByText(/Scanned pages need/));
        for (const lang of ["tr","en"]) {
            await upload.setInputFiles({...fixture(lang),name:lang==="en"?"Orchid-demo.pdf":"trial.docx"});
            await button("Analyze resume").click();
            await button("Skills & profile").waitFor();
        }
        await capture("02-resume","resume","Resume analysis",found("Analysis warnings"));
        await button("Skills & profile").click();
        const accepted=edit("accepted").getByRole("combobox");
        await inspectMenu(accepted);
        for(const skill of ["Python","FastAPI","SQL"]) await pick(accepted,skill,true);
        await main.locator("dl div").filter({has:page.locator("dt",{hasText:/^Accepted$/})}).getByText("3",{exact:true}).waitFor();
        await capture("03-profile","profile","Skills & profile",heading("Detected skills by category"));
        await button("Job preferences").click();
        await pick(edit("roles").getByRole("combobox"),"Backend Developer",true);
        await fill("years","2");
        await fill("country","Türkiye");
        await button("Confirm preferences").click();
        await capture("04-preferences","preferences","Job preferences",button("Job matches"));
        await button("Job matches").click();
        await button("Generate matches").click();
        const first=heading("1. Backend Developer");
        const last=heading("3. Editorial Assistant");
        await last.waitFor({timeout:180000});
        await capture("05-matches","matches","Job matches",last);
        if (process.env.CM_UI_CLOCK) {
            const observed=JSON.parse(fs.readFileSync(path.join(output,"../last-request.json"),"utf8"));
            assert.equal(observed.backend,"local_e5");
            assert.equal(observed.revision,"614241f622f53c4eeff9890bdc4f31cfecc418b3");
            assert.equal(observed.profile,"legacy");
            assert.deepEqual(await main.locator(".cm-job-title").allTextContents(),observed.titles);
            const metrics=await main.locator('[data-testid="stMetricValue"]').allTextContents();
            assert.deepEqual(metrics,observed.metrics);
            assert.ok(observed.job_only && observed.private_markers_absent);
            assert.equal(observed.external_events,0);
        }
        const details=found("Match details");
        await details.click();
        await capture("06-details","matches","Job matches",found("Retrieval scores"),details);
        await nav("gaps","Skill gap analysis",heading("Matched required skills"));
        await capture("07-gaps","gaps","Skill gap analysis",found("Assessable jobs"));
        await nav("status","System status",heading("Job embedding cache"));
        await capture("08-status","status","System status",heading("Storage and availability"));
        await nav("about","Methodology",heading("Frozen exploratory evaluation"));
        await nav("status","System status",heading("Job embedding cache"));
        await pick(side.getByRole("combobox",{name:"Language / Dil"}),"Türkçe");
        currentLanguage="tr";
        await settled("status","Sistem durumu",heading("Depo ve ilan durumu"));
        await nav("overview","CareerMatch AI",button("Çevrimdışı demoyu aç"),"Genel bakış");
        await capture("10-turkish-overview","overview","CareerMatch AI",button("Çevrimdışı demoyu aç"));
        await nav("matches","İş eşleşmeleri",last);
        await capture("11-turkish-results","matches","İş eşleşmeleri",last);
        await nav("about","Yöntem",heading("Eşleştirme adımları"));
        await capture("09-methodology","about","Yöntem",heading("Eşleştirme adımları"));
        for(const width of [1024,768,390,320]){
            await page.setViewportSize({width,height:width<=390?844:1024});
            await page.waitForFunction(w=>innerWidth===w,width);
            await nav("preferences","İş tercihleri",button("Tercihleri onayla"));
            await fit();
            await inspectMenu(edit("roles").getByRole("combobox"));
            await nav("matches","İş eşleşmeleri",last);
            await fit();
            if(width===390) await capture("12-mobile-results","matches","İş eşleşmeleri",last,first);
            const sizes=await first.evaluate(el=>{
                const employer=el.closest('[data-testid="stVerticalBlockBorderWrapper"]')?.querySelector('[data-testid="stText"]')
                    || [...document.querySelectorAll('[data-testid="stText"]')].find(x=>x.textContent.includes("Synthetic Studio"));
                const oldH=el.textContent,oldE=employer.textContent;
                el.textContent="Senior Distributed Systems and Data Platform Engineer / Kıdemli Dağıtık Sistemler ve Veri Platformu Mühendisi";
                employer.textContent="International Software Research and Application Services / Uluslararası Yazılım Araştırmaları ve Uygulama Hizmetleri";
                const values=[el.scrollWidth-el.clientWidth,employer.scrollWidth-employer.clientWidth];
                el.textContent=oldH;employer.textContent=oldE;
                return values;
            });
            assert.ok(sizes.every(x=>x<=1),"Long text overflow "+sizes);
            const detail=found("Eşleşme ayrıntıları");
            if(await detail.locator("xpath=ancestor::details[1]").getAttribute("open")===null) await detail.click();
            await found("Getirim puanları").waitFor();
            await fit();
            await nav("gaps","Beceri açığı analizi",heading("Eşleşen zorunlu beceriler"));
            await fit();
            console.log("Responsive forms, cards, components and evidence",width,sizes);
        }
        await page.setViewportSize({width:1440,height:1000});
        if (process.env.CM_UI_CLOCK) {
            await nav("matches","İş eşleşmeleri",last);
            fs.writeFileSync(path.join(root,"artifacts","final-ui","clock.txt"),"25200");
            const stale = main.getByText(/Kayıtlı sıralama güncel değil/);
            await stale.waitFor({timeout:45000});
            assert.equal(await main.locator(".cm-job-title").count(),0);
            await capture("14-stale-results","matches","İş eşleşmeleri",stale);
            await nav("gaps","Beceri açığı analizi",stale);
            assert.equal(await main.locator(".cm-bars").count(),0);
            await button("İş eşleşmeleri").click();
            await button("Eşleşmeleri oluştur").click();
            await last.waitFor({timeout:120000});
        }
        await verifySecondSession(browser, main, side, errors);
        await nav("gaps","Beceri açığı analizi",heading("Eşleşen zorunlu beceriler"));
        await menuOpen();
        await side.getByRole("button",{name:"Aday verilerini temizle"}).click();
        await found("Dönen ilanların kanıtlarını görmek için eşleşmeleri oluştur.").waitFor();
        assert.deepEqual(errors,[]);
    } catch (err) {
        console.error("Verification failed on", await main.locator("h1").allTextContents());
        throw err;
    } finally {
        await browser.close();
    }
}
verify().catch(err=>{console.error(err);process.exitCode=1;});
