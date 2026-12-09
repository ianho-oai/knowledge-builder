// Optional browser integration. Use a local Playwright installation and headless browser.
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {execFileSync} = require("node:child_process");
const assert = require("node:assert/strict");
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const root = path.join(__dirname, "..");
const store = fs.mkdtempSync(path.join(os.tmpdir(), "kb-browser-"));
const env = {...process.env, KB_HOME: store, PYTHONDONTWRITEBYTECODE: "1"};

function call(tool, args) {
  return JSON.parse(execFileSync("python3", [path.join(root,"server.py"), tool], {
    input: JSON.stringify(args), encoding: "utf8", env
  }));
}

(async () => {
  let browser;
  try {
    const sample = call("kb_demo", {scenario:"payments"});
    browser = await chromium.launch({headless:true,timeout:15000,
      ...(process.env.KB_CHROMIUM ? {executablePath:process.env.KB_CHROMIUM} : {})});
    const page = await browser.newPage({viewport:{width:320,height:840}});
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    await page.exposeFunction("invokeKB", call);
    // The iframe uses the production UI and the real local engine. The outer page implements the host bridge.
    await page.setContent('<meta name="viewport" content="width=device-width"><style>*{box-sizing:border-box}body{margin:0}iframe{width:100%;border:0;height:830px}</style><iframe></iframe>');
    await page.evaluate(html => {
      const frame=document.querySelector("iframe");
      window.addEventListener("message", async e=>{
        if(e.source!==frame.contentWindow || !e.data.id)return;
        const m=e.data;
        try {
          const result=m.method==="tools/call"?{structuredContent:await window.invokeKB(m.params.name,m.params.arguments)}:{};
          e.source.postMessage({jsonrpc:"2.0",id:m.id,result},"*");
        }catch(err){
          e.source.postMessage({jsonrpc:"2.0",id:m.id,error:{message:String(err)}},"*");
        }
      });
      frame.srcdoc=html;
    },fs.readFileSync(path.join(root,"ui/panel.html"),"utf8"));
    const ui=page.frameLocator("iframe");
    await ui.getByRole("button",{name:/Sample · Payments API retirement/}).click();
    await ui.getByRole("combobox").selectOption("1");
    await ui.getByRole("button",{name:"Save answer"}).click();
    await ui.getByRole("heading",{name:"What should we do while request logs are unavailable?"}).waitFor();
    const next=ui.locator(".callout").filter({has:ui.getByRole("heading",{name:/What should we do/})});
    await next.getByRole("combobox").selectOption("0");
    await next.getByRole("button",{name:"Save answer"}).click();
    await ui.getByText("Saved decisions",{exact:true}).click();
    await next.getByText(/Saved answer:/).waitFor();
    const state=call("kb_get",{run:sample.id});
    assert.equal(state.questions[0].status,"ready");
    call("kb_build",{run:sample.id,expected_revision:state.revision});
    await ui.getByRole("button",{name:"Refresh",exact:true}).click();
    await ui.getByRole("heading",{name:"Verify",exact:true}).waitFor();
    await ui.getByRole("button",{name:"Continue in chat"}).waitFor();
    assert.equal(await ui.getByRole("navigation").count(),0);
    assert.equal(await ui.locator("pre").count(),0);
    assert.equal(await ui.locator("body").evaluate(e=>e.scrollWidth<=e.clientWidth),true);
    const guide = call("kb_hub", {run:sample.id,candidate:call("kb_get",{run:sample.id}).candidate}).hub;
    const hub = fs.readFileSync(path.join(root,"ui/hub.html"),"utf8").replace("__KB_DATA__",JSON.stringify(guide));
    await page.setContent(hub);
    const search = page.getByRole("searchbox");
    await search.fill("Where can I find which integrations are still configured for the older in-house rollout?");
    await page.getByRole("link",{name:/Which integrations could break/}).waitFor();
    await search.fill("gardening orchid fertilizer");
    await page.getByText(/No matching topics/).waitFor();
    assert.deepEqual(errors,[]);
    console.log("PASS: actual panel in 320px Chromium, two decisions, persistent readback, refresh and compact progress.");
  } finally {
    if(browser)await browser.close();
    fs.rmSync(store,{recursive:true,force:true});
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
