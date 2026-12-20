const {chromium} = require("/browser/package");
const fs = require("fs");
const {createHash} = require("crypto");

async function run() {
  const origin = "http://127.0.0.1:8080";
  for (let i = 0; i < 40; i++) {
    if ((await fetch(origin + "/ready").catch(() => null))?.ok) break;
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  const browser = await chromium.launch({headless: true});
  try {
    const page = await browser.newPage({ viewport: {width: 360, height: 720} });
    page.setDefaultTimeout(5000);
    async function login(name) {
      const input = fs.readFileSync("/fixture/password", "utf8").trim() + name;
      const value = createHash("sha256").update(input).digest("hex");
      await page.getByLabel("Account").fill(name);
      await page.getByLabel("Access token").fill(value);
      await page.getByRole("button", {name: "Sign in"}).press("Enter");
    }
    await page.goto(origin);
    await login("one");
    await page.getByLabel("Request", {exact:true}).fill("Synthetic receipt");
    await page.getByRole("button", {name: "Save request"}).press("Enter");
    await page.getByText("Receipt saved in the development inbox.").waitFor();
    const link = page.url();
    await page.getByRole("button", {name:"Sign out"}).click();
    await page.getByLabel("Account").waitFor();
    await page.goto(link);
    await login("one");
    await page.getByText("Synthetic receipt").waitFor();
    await page.getByRole("button", {name:"Sign out"}).click();
    await page.getByLabel("Account").waitFor();
    await login("two");
    await page.getByText("Check your sign-in and access to this request.").waitFor();
    if (await page.getByText("Synthetic receipt").count()) throw Error("Access");
    console.log("Browser submission, capture, fresh login and ownership passed.");
  } finally {
    await browser.close();
  }
}
run().catch(() => { console.error("Pilot browser check failed"); process.exitCode=1; });
