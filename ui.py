"""Responsive presentation for the seller and the public demo listing."""

from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

import streamlit as st

from photo import PHOTO

IST = ZoneInfo("Asia/Kolkata")

STYLE = """
<style>
:root {color-scheme:light}
.stApp, [data-testid="stHeader"] {background:#f5f7fb;color:#102348}
.stApp {font-family:Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif}
[data-testid="stHeader"] {height:0;visibility:hidden}
[data-testid="stMainBlockContainer"] {max-width:1040px;padding:1.3rem 2.2rem 3rem}
[data-testid="stVerticalBlock"] {gap: .78rem}
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stContainer"] {border-radius:18px}
div[class*="st-key-card"]{background:white;border:1px solid #dfe5f0;border-radius:18px;
padding:22px 24px;box-shadow:0 5px 16px #18305906}
.stApp p,.stApp label,.stApp [data-testid="stWidgetLabel"] p{color:#1a3154;font-size:15px;line-height:1.43}
.stApp [data-testid="stWidgetLabel"] p{font-weight:600;font-size:14px}
.stApp [data-testid="stCaptionContainer"] p{font-size:13px;color:#526682}
.stApp button {min-height:42px;border-radius:11px}
.stApp button p{color:inherit;font-weight:600;line-height:1.25}
.stApp button[kind="primary"],.stApp button[kind="primaryFormSubmit"]{
background:#155bec;border-color:#155bec;color:#fff;min-height:48px}
.stApp button[kind="primary"]:disabled,.stApp button[kind="primaryFormSubmit"]:disabled{opacity:.5}
.stApp button[kind="secondary"],.stApp button[kind="secondaryFormSubmit"]{border:1px solid #ced8e9;color:#153560;background:white}
.stApp button:hover:not(:disabled){box-shadow:0 3px 8px #164b9a19}
.stApp input,.stApp textarea{font-size:16px!important;color:#102348!important;-webkit-text-fill-color:#102348!important}
.stApp [data-baseweb=base-input],.stApp [data-baseweb=select]>div,.stApp [data-baseweb=textarea] {background:#f5f8fd;color:#102348}
.stApp [data-testid="stForm"]{border:0;padding:0}
.sb-nav,.sb-pair,.sb-step,.sb-brand,.sb-flow{display:flex;align-items:center;gap:10px}
.sb-nav,.sb-pair{justify-content:space-between}
.sb-nav{padding:0 0 5px}.sb-brand{font-size:21px;font-weight:800;letter-spacing:-.65px}
.sb-logo{display:grid;grid-template-columns:repeat(2,8px);gap:3px;background:#1658ea;padding:8px;border-radius:11px;transform:rotate(-6deg)}
.sb-logo i{display:block;height:8px;border-radius:2px;background:white}.sb-logo i:last-child{background:#98dfff}
.sb-badge{font-size:12px;font-weight:600;letter-spacing:.05px;background:#e4ecfd;color:#2552a0;border-radius:20px;padding:6px 11px}
.sb-hero{border-radius:19px;overflow:hidden;position:relative;background:#102e65;isolation:isolate}
.sb-hero img{position:absolute;right:0;top:0;height:100%;width:51%;object-fit:cover;z-index:-2}
.sb-hero:after{content:"";position:absolute;inset:0;z-index:-1;background:linear-gradient(90deg,#102e65 48%,#102e65d9 52%,transparent 73%)}
.sb-copy{padding:25px 30px;width:64%;color:white}
.sb-title{font-size:clamp(25px,3.3vw,37px);line-height:1.1;font-weight:760;letter-spacing:-1.25px;margin:7px 0 9px}
.sb-sub{color:#d2e4ff;font-size:15px;line-height:1.4}
.sb-kicker{font-size:11px;font-weight:750;color:#a5d5ff;letter-spacing:1.45px;text-transform:uppercase}
.sb-flow{gap:7px;margin:3px 0 5px}.sb-step{font-size:13px;flex:1;color:#5d6f8b;border-bottom:3px solid #dce4f1;padding:4px 0 10px;font-weight:550}
.sb-step.active{color:#124ed5;border-color:#155bec}.sb-step.done{color:#0a7760;border-color:#179e82}
.sb-step span{font-size:12px;background:#e5ebf4;border-radius:50%;text-align:center;min-width:23px;line-height:23px}
.active span{background:#155bec;color:white}.done span{background:#d7f5ea}
.sb-h{font-size:21px;line-height:1.25;font-weight:750;letter-spacing:-.6px;color:#102348}
.sb-pair{padding:9px 0;font-size:14px;line-height:1.4;color:#425676;border-bottom:1px solid #ebeff6}
.sb-pair b{text-align:right;color:#112952;overflow-wrap:anywhere}
.sb-note{font-size:14px;color:#425676;line-height:1.5;overflow-wrap:anywhere}
.sb-result{background:#eaf5ff;padding:17px 19px;border-radius:13px;color:#114aae;font-size:14px;line-height:1.45}
.sb-result b{font-size:30px;letter-spacing:-.9px;display:block;color:#0a367f}
.sb-proof{background:#eff3fa;padding:11px 14px;color:#223f68;overflow-wrap:anywhere;border-radius:10px;font-size:15px;line-height:1.5}
.sb-shot{border-radius:13px;width:100%;max-height:220px;object-fit:cover;margin:0}
.sb-foot{text-align:center;color:#586d89;font-size:12px;margin:9px 0 28px;line-height:1.5}
@media(max-width:720px){
[data-testid="stMainBlockContainer"]{padding: .85rem .85rem 2rem}
div[class*="st-key-card"]{padding:16px 15px;border-radius:15px}
.sb-sub{font-size:13px}.sb-copy{padding:17px 16px;width:69%}.sb-hero img{width:49%}
.sb-hero:after{background:linear-gradient(90deg,#102e65 51%,#102e65dc 58%,transparent 86%)}
.sb-kicker{font-size:10px}.sb-brand{font-size:19px}.sb-badge{font-size:11px}
.sb-step{font-size:12px;gap:5px}.sb-step span{min-width:20px;line-height:20px}
.sb-flow{gap:5px;margin:0}.sb-h{font-size:19px}.sb-title{font-size:24px}
.stApp [data-testid="stVerticalBlock"]{gap:.65rem}
.stApp [data-testid="stHorizontalBlock"]{flex-wrap:wrap}
.stApp [data-testid="stColumn"]{flex:1 1 100%!important;min-width:0!important}
.stApp [data-testid="stBaseButton-segmented_control"] p{font-size:13px}
}
</style>"""


def html(markup):
    st.markdown(markup, unsafe_allow_html=True)


def banner(buyer=False):
    html(STYLE)
    html(
        '<div class="sb-nav"><div class="sb-brand"><div class="sb-logo"><i></i><i></i><i></i><i></i></div>Smart Batch</div><div class="sb-badge">'
        + ("Buyer demo" if buyer else "Webstore demo")
        + "</div></div>"
    )


def hero(title, subtitle):
    html(
        f'<div class="sb-hero"><img alt="Box of six fudge brownies" src="data:image/webp;base64,{PHOTO}"><div class="sb-copy"><div class="sb-kicker">The Oven Club</div><div class="sb-title">{escape(title)}</div><div class="sb-sub">{escape(subtitle)}</div></div></div>'
    )


def progress(stage):
    steps = ["Batch", "Review", "Preview", "Share"]
    line = ""
    for i, label in enumerate(steps):
        css = "done" if i < stage else "active" if i == stage else ""
        number = "✓" if i < stage else str(i + 1)
        line += f'<div class="sb-step {css}"><span>{number}</span>{label}</div>'
    html('<div class="sb-flow">' + line + "</div>")


def heading(value):
    html(f'<div class="sb-h">{escape(value)}</div>')


def note(value):
    html(f'<div class="sb-note">{escape(value)}</div>')


def pair(label, value):
    html(
        f'<div class="sb-pair"><span>{escape(label)}</span><b>{escape(str(value))}</b></div>'
    )


def result(large, small):
    html(f'<div class="sb-result"><b>{escape(large)}</b>{escape(small)}</div>')


def listing(row, photo=True):
    if photo and "brownie" in row["item"].lower():
        html(
            f'<img class="sb-shot" src="data:image/webp;base64,{PHOTO}" alt="Fudge brownies in a bakery box">'
        )
    heading(row["item"])
    pair("Price per box", f"₹{row['price']:,} for {row['pack']} pieces")
    pair("Available", f"{row['available']} boxes" if row["available"] != 1 else "1 box")
    pair("Pickup", row["pickup"])
    pair(
        "Orders close",
        datetime.fromtimestamp(row["cutoff"], IST).strftime("%d %b %Y, %I:%M %p IST"),
    )


def footer():
    html(
        '<div class="sb-foot">Independent prototype for Razorpay Webstore<br>Use sample data only. No money moves.</div>'
    )
