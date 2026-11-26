const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const { chromium } = require(process.env.CM_PLAYWRIGHT || "playwright-core");

const root = path.resolve(__dirname, "..");
const output = path.join(root, "artifacts", "streamlit-ui");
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

async function verify() {
    fs.mkdirSync(output, {recursive:true});
    const browser = await chromium.launch({headless:true, executablePath:process.env.CM_CHROME});
    const page = await browser.newPage({viewport:{width:1440,height:1000}, reducedMotion:"reduce"});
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
        if (await exp.isVisible()) await exp.click();
        await nav.waitFor();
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
    async function nav(screen,title,evidence) {
        await menuOpen();
        await side.getByRole("radiogroup").getByText(title,{exact:true}).click();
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
        await input.focus();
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
        console.log("Dropdown",colors);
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
        await button("Explore offline demo").click();
        const upload=main.locator('input[type="file"]');
        await upload.setInputFiles({name:"bad.pdf",mimeType:"application/pdf",buffer:Buffer.from("invalid")});
        await button("Analyze resume").click();
        await main.getByText("This document could not be read.",{exact:false}).waitFor();
        for (const lang of ["tr","en"]) {
            await upload.setInputFiles(fixture(lang));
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
        const details=found("Match details");
        await details.click();
        await capture("06-details","matches","Job matches",found("Retrieval scores"),details);
        await nav("gaps","Skill gap analysis",heading("Matched required skills"));
        await capture("07-gaps","gaps","Skill gap analysis",found("Assessable jobs"));
        await nav("status","System status",heading("Job embedding cache"));
        await capture("08-status","status","System status",heading("Storage and availability"));
        await pick(side.getByRole("combobox",{name:"Language / Dil"}),"Türkçe");
        currentLanguage="tr";
        await capture("09-turkish","status","Sistem durumu",heading("Depo ve ilan durumu"));
        await nav("about","Yöntem",heading("Eşleştirme adımları"));
        await capture("11-methodology","about","Yöntem",heading("Eşleştirme adımları"));
        for(const width of [768,390]){
            await page.setViewportSize({width,height:width===390?844:1024});
            await nav("preferences","İş tercihleri",button("Tercihleri onayla"));
            await fit();
            await inspectMenu(edit("roles").getByRole("combobox"));
            await nav("matches","İş eşleşmeleri",last);
            await fit();
            if(width===390) await capture("10-narrow","matches","İş eşleşmeleri",last,first);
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
        await menuOpen();
        await side.getByRole("button",{name:"Aday verilerini temizle"}).click();
        await found("Dönen ilanların kanıtlarını görmek için eşleşmeleri oluştur.").waitFor();
        assert.deepEqual(errors,[]);
    } catch (err) {
        console.error((await page.locator("body").ariaSnapshot()).slice(0,8000));
        throw err;
    } finally {
        await browser.close();
    }
}
verify().catch(err=>{console.error(err);process.exitCode=1;});
