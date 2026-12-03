import json
import sys

from playwright.sync_api import sync_playwright


MAX_SOURCE_LENGTH = 30000

SUPPORTED_ACTIVITIES = {
    "html_structure",
    "html_content",
    "html_forms",
    "responsive_css",
    "javascript_interaction",
}


def source(workspace, key):
    value = workspace.get(key, "")

    if not isinstance(value, str):
        raise ValueError("Invalid source code.")

    if len(value) > MAX_SOURCE_LENGTH:
        raise ValueError("Source code exceeds limit.")

    return value


def exists(page, selector):
    return page.locator(selector).count() > 0


def has_text(page, selector):
    return page.locator(selector).evaluate_all(
        """elements => elements.some(
            element => element.textContent.trim().length > 0
        )"""
    )


def labelled_input(page, input_type):

    return page.locator(
        f"form input[type='{input_type}']"
    ).evaluate_all(
        """elements => elements.some(
            element =>
                element.labels &&
                Array.from(element.labels).some(
                    label => label.textContent.trim().length > 0
                )
        )"""
    )


def grade_html_structure(page, html):

    return [
        (
            "html5_document",
            html.lstrip().lower().startswith("<!doctype html>")
            and has_text(page, "title"),
        ),
        ("header", has_text(page, "header")),
        ("main", exists(page, "main")),
        (
            "heading_and_paragraph",
            has_text(page, "main h1, main h2")
            and has_text(page, "main p"),
        ),
        ("footer", has_text(page, "footer")),
    ]


def grade_html_content(page):

    return [
        (
            "navigation",
            has_text(page, "nav a[href]:not([href=''])"),
        ),
        (
            "accessible_image",
            exists(
                page,
                "img[src]:not([src=''])[alt]:not([alt=''])",
            ),
        ),
        (
            "unordered_list",
            page.locator("ul li").count() >= 2,
        ),
        ("table_headings", has_text(page, "table th")),
        ("table_data", has_text(page, "table td")),
    ]


def grade_html_forms(page):

    return [
        ("name_input", labelled_input(page, "text")),
        ("email_input", labelled_input(page, "email")),
        ("password_input", labelled_input(page, "password")),
        (
            "required_validation",
            all(
                exists(page, f"form input[type='{kind}'][required]")
                for kind in ("text", "email", "password")
            ),
        ),
        (
            "submit_control",
            exists(
                page,
                "form button[type='submit'], "
                "form button:not([type]), "
                "form input[type='submit']",
            ),
        ),
    ]



def grade_responsive_css(page):

    print(
        "[CSS] Starting responsive grading",
        file=sys.stderr,
        flush=True,
    )

    failed = [
        ("card_layout", False),
        ("typography", False),
        ("spacing", False),
        ("borders", False),
        ("responsive_layout", False),
    ]

    def inspect_layout(target):

        return target.evaluate(
            """() => {

                const container = document.querySelector(".cards");

                if (!container) {
                    return null;
                }

                const cards = Array.from(
                    container.querySelectorAll(".card")
                );

                if (cards.length < 2) {
                    return null;
                }

                const containerStyle = getComputedStyle(container);
                const cardStyle = getComputedStyle(cards[0]);

                const number = value => parseFloat(value) || 0;

                const rectangle = element => {

                    const rect = element.getBoundingClientRect();

                    return {
                        x: rect.x,
                        y: rect.y,
                        width: rect.width,
                        height: rect.height
                    };
                };

                return {
                    display: containerStyle.display,
                    gap: Math.max(
                        number(containerStyle.rowGap),
                        number(containerStyle.columnGap)
                    ),
                    padding: number(cardStyle.paddingTop),
                    fontSize: number(cardStyle.fontSize),
                    border: number(cardStyle.borderTopWidth),
                    radius: number(cardStyle.borderTopLeftRadius),
                    hasText: cards[0].textContent.trim().length > 0,
                    first: rectangle(cards[0]),
                    second: rectangle(cards[1]),
                    noOverflow:
                        document.documentElement.scrollWidth
                        <= window.innerWidth
                };
            }"""
        )

    print(
        "[CSS] Inspecting desktop layout",
        file=sys.stderr,
        flush=True,
    )

    desktop = inspect_layout(page)

    if not desktop:
        return failed

    print(
        "[CSS] Creating independent mobile page",
        file=sys.stderr,
        flush=True,
    )

    document = page.content()

    browser = page.context.browser

    mobile_context = browser.new_context(
        viewport={
            "width": 375,
            "height": 812,
        },
        java_script_enabled=False,
        accept_downloads=False,
        service_workers="block",
    )

    try:

        mobile_context.route(
            "**/*",
            lambda route: route.abort(),
        )

        mobile_page = mobile_context.new_page()

        mobile_page.set_default_timeout(3000)

        mobile_page.set_content(
            document,
            wait_until="domcontentloaded",
            timeout=5000,
        )

        print(
            "[CSS] Inspecting mobile layout",
            file=sys.stderr,
            flush=True,
        )

        mobile = inspect_layout(mobile_page)

        desktop_first = desktop["first"]
        desktop_second = desktop["second"]

        desktop_side_by_side = (
            abs(
                desktop_first["y"]
                - desktop_second["y"]
            ) < 10
            and desktop_second["x"] >= (
                desktop_first["x"]
                + desktop_first["width"]
                - 1
            )
        )

        mobile_stacked = False

        if mobile:

            mobile_first = mobile["first"]
            mobile_second = mobile["second"]

            mobile_stacked = (
                mobile_second["y"] >= (
                    mobile_first["y"]
                    + mobile_first["height"]
                    - 1
                )
                and abs(
                    mobile_first["x"]
                    - mobile_second["x"]
                ) < 10
                and mobile["noOverflow"]
            )

        visible_cards = (
            desktop_first["width"] > 0
            and desktop_first["height"] > 0
            and desktop_second["width"] > 0
            and desktop_second["height"] > 0
        )

        checks = [
            (
                "card_layout",
                visible_cards
                and desktop["display"] in (
                    "flex",
                    "grid",
                    "inline-flex",
                    "inline-grid",
                ),
            ),
            (
                "typography",
                desktop["fontSize"] >= 14
                and desktop["hasText"],
            ),
            (
                "spacing",
                desktop["gap"] >= 8
                and desktop["padding"] >= 8,
            ),
            (
                "borders",
                desktop["border"] > 0
                or desktop["radius"] > 0,
            ),
            (
                "responsive_layout",
                visible_cards
                and desktop_side_by_side
                and mobile_stacked
                and desktop["noOverflow"],
            ),
        ]

        print(
            "[CSS] Responsive grading completed",
            file=sys.stderr,
            flush=True,
        )

        return checks

    finally:
        mobile_context.close()


def grade_javascript(page):

    selectors = (
        "#count",
        "#increment",
        "#reset",
    )

    if not all(exists(page, item) for item in selectors):

        return [
            ("counter_controls", False),
            ("initial_value", False),
            ("increment_once", False),
            ("increment_twice", False),
            ("reset", False),
        ]

    counter = page.locator("#count").first
    increment = page.locator("#increment").first
    reset = page.locator("#reset").first

    initial = counter.inner_text().strip() == "0"

    increment.click(timeout=1500)
    once = counter.inner_text().strip() == "1"

    increment.click(timeout=1500)
    twice = counter.inner_text().strip() == "2"

    reset.click(timeout=1500)
    reset_correct = counter.inner_text().strip() == "0"

    return [
        ("counter_controls", True),
        ("initial_value", initial),
        ("increment_once", once),
        ("increment_twice", twice),
        ("reset", reset_correct),
    ]


def run(payload):

    activity = payload["activity"]
    workspace = payload["workspace"]

    if activity not in SUPPORTED_ACTIVITIES:
        raise ValueError("Unsupported activity.")

    html = source(workspace, "html")
    css = source(workspace, "css")
    javascript = source(workspace, "javascript")

    if not html.strip():
        return {"checks": [False] * 5}

    with sync_playwright() as playwright:

        browser = playwright.chromium.launch(
            headless=True,
            args=["--disable-dev-shm-usage"],
        )

        try:

            context = browser.new_context(
                viewport={
                    "width": 1280,
                    "height": 800,
                },
                accept_downloads=False,
                service_workers="block",
                java_script_enabled=(
                    activity == "javascript_interaction"
                ),
            )

            context.route(
                "**/*",
                lambda route: route.abort(),
            )

            page = context.new_page()

            page.set_default_timeout(1500)

            if css:

                import re

                safe_css = re.sub(
                    r"</style",
                    lambda match: r"<\\/style",
                    css,
                    flags=re.IGNORECASE,
                )

                stylesheet = "<style>" + safe_css + "</style>"

                head_end = re.search(
                    r"</head\\s*>",
                    html,
                    flags=re.IGNORECASE,
                )

                if head_end:
                    position = head_end.start()
                    html = (
                        html[:position]
                        + stylesheet
                        + html[position:]
                    )
                else:
                    html += stylesheet

            print(
                "[BROWSER] Rendering document",
                file=sys.stderr,
                flush=True,
            )

            page.set_content(
                html,
                wait_until="domcontentloaded",
                timeout=5000,
            )

            if (
                activity == "javascript_interaction"
                and javascript
            ):
                page.add_script_tag(content=javascript)

            if activity == "html_structure":
                checks = grade_html_structure(page, html)

            elif activity == "html_content":
                checks = grade_html_content(page)

            elif activity == "html_forms":
                checks = grade_html_forms(page)

            elif activity == "responsive_css":
                checks = grade_responsive_css(page)

            else:
                checks = grade_javascript(page)

            return {
                "checks": [
                    bool(passed)
                    for _, passed in checks
                ],
            }

        finally:
            browser.close()


if __name__ == "__main__":

    try:
        payload = json.loads(sys.stdin.read(512000))
        result = run(payload)

        print(json.dumps(result))

    except Exception as exc:

        print(json.dumps({
            "error": type(exc).__name__,
        }))

        sys.exit(1)