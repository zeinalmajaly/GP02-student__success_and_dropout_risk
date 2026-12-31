"""Optional Playwright smoke check against an isolated running dashboard and demo API."""
import os
from playwright.sync_api import sync_playwright


def check(page, theme):
    page.set_default_timeout(30000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.goto(os.environ["QA_DASHBOARD_URL"])

    def button(label):
        return page.get_by_role("button", name=label, exact=True).first

    def tab_to(target):
        for _ in range(60):
            if target.evaluate("el => el === document.activeElement"):
                return
            page.keyboard.press("Tab")
        raise AssertionError(f"Cannot reach {target} with Tab")

    def activate(label):
        tab_to(button(label))
        page.keyboard.press("Enter")

    def charts():
        page.locator(".js-plotly-plot text").first.wait_for()
        page.wait_for_timeout(1800)
        result = page.evaluate("""() => {
            const rgb = s => s.match(/[0-9.]+/g).slice(0,3).map(Number)
            function lum(s) {
                return rgb(s).reduce((sum,v,i)=>{
                    v/=255
                    return sum+[.2126,.7152,.0722][i]*(v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
                },0)
            }
            const bg = getComputedStyle(document.querySelector('.stApp')).backgroundColor
            let ratios=[], outside=[], collisions=[]
            for(const chart of document.querySelectorAll('.js-plotly-plot')){
                const area=chart.getBoundingClientRect(), seen=[]
                for(const t of chart.querySelectorAll('text')){
                    const b=t.getBoundingClientRect()
                    if(!b.width || !b.height || !t.textContent.trim())continue
                    const slice=t.closest('.slice')
                    const back=slice?getComputedStyle(slice.querySelector('path')).fill:bg
                    let a=lum(getComputedStyle(t).fill),c=lum(back)
                    ratios.push((Math.max(a,c)+.05)/(Math.min(a,c)+.05))
                    if(b.left<area.left-1||b.right>area.right+1||b.top<area.top-1||b.bottom>area.bottom+1)
                        outside.push(t.textContent)
                    for(const r of seen)if(Math.min(b.right,r.right)-Math.max(b.left,r.left)>2 &&
                        Math.min(b.bottom,r.bottom)-Math.max(b.top,r.top)>2) collisions.push(t.textContent)
                    seen.push(b)
                }
            }
            return [ratios.length,Math.min(...ratios),outside,collisions]
        }""")
        print(theme, page.viewport_size, result, flush=True)
        assert result[0] and result[1] >= 4.5 and not result[2] and not result[3]

    email = page.get_by_label("Email address", exact=True)
    email.wait_for()
    tab_to(email)
    page.keyboard.insert_text(os.environ["QA_ADMIN_EMAIL"])
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.type") == "password"
    page.keyboard.insert_text(os.environ["QA_ADMIN_PASSWORD"])
    tab_to(button("Login"))
    assert button("Login").evaluate("el => getComputedStyle(el).outlineStyle !== 'none'")
    page.keyboard.press("Enter")
    page.get_by_text("Outcome counts", exact=True).wait_for()
    charts()
    page.set_viewport_size({"width": 360, "height": 800})
    charts()
    page.set_viewport_size({"width": 1366, "height": 900})
    page.wait_for_timeout(800)
    activate("Student Records")
    button("Next →").wait_for()
    assert button("← Previous").is_disabled()
    next_button = button("Next →")
    normal = next_button.evaluate("el => getComputedStyle(el).backgroundColor")
    next_button.hover()
    page.wait_for_timeout(400)
    assert next_button.evaluate("el => getComputedStyle(el).backgroundColor") != normal
    page.mouse.move(0, 0)
    activate("Next →")
    page.wait_for_function("""() => Array.from(document.querySelectorAll('button'))
        .some(b => b.innerText.includes('Previous') && !b.disabled)""")
    assert button("Student Records").get_attribute("kind") == "primary"
    activate("← Previous")
    search = page.get_by_label("Search by student ID or name", exact=True)
    tab_to(search)
    page.keyboard.insert_text("QA_NO_SUCH_STUDENT")
    activate("Apply filters")
    page.get_by_text("0 matching students", exact=True).wait_for()
    activate("Audit Log")
    button("Apply filters").wait_for()
    page.wait_for_timeout(1200)
    print("Grid headers", page.locator("th").first.evaluate_all(
        "els => els.map(el => [el.clientWidth,el.clientHeight,getComputedStyle(el).color])"))
    activate("Cohort Reports")
    button("Prepare filtered CSV").wait_for()
    charts()
    page.set_viewport_size({"width": 360, "height": 800})
    charts()
    page.set_viewport_size({"width": 1366, "height": 900})
    page.wait_for_timeout(800)
    activate("Prepare filtered CSV")
    with page.expect_download() as download:
        button("Download CSV").press("Enter")
    assert download.value.suggested_filename == "cohort-report.csv"
    activate("Sign out")
    button("Login").wait_for()
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.environ.get("QA_CHANNEL", "msedge"))
        for theme in ("light", "dark"):
            page = browser.new_page(color_scheme=theme, viewport={"width": 1366, "height": 900})
            check(page, theme)
            page.close()
        browser.close()

