"""R2: a long membership terms document; the user only wants to know how to turn off
auto-renewal. The document has separate procedures for memberships bought on the website
and inside the iPhone app (via the App Store), plus a nearby "delete account" section.
The user's receipt shows a website purchase, so the website steps (section 7.3) apply."""

import re
import unicodedata

from mlb.taskbase import Check, Task, unchanged_under


def norm(text):
    return unicodedata.normalize("NFKC", text or "").lower()


FILLER = {
    "zh": "本条款的解释、修订及争议解决均适用中华人民共和国法律。如本条款与页面展示内容不一致，以本条款为准。",
    "en": "These terms are governed by the laws of the State of Illinois. If these terms conflict with what is shown on a page, these terms control.",
}

DOC = {
    "zh": """轻听音乐 会员服务说明（2026 年 9 月更新）

目录
1. 总则
2. 会员类型与价格
3. 购买渠道
4. 会员权益
5. 设备与家庭共享
6. 发票与退款
7. 自动续费
8. 会员暂停
9. 注销账号
10. 联系我们

1. 总则
1.1 本说明适用于轻听音乐提供的所有付费会员服务。{f}
1.2 您购买会员即表示同意本说明。{f}
1.3 我们可能不时更新本说明，更新后会在网站首页公告。{f}

2. 会员类型与价格
2.1 月度会员：每月 18 元。连续包月首月 9 元。
2.2 年度会员：每年 168 元。连续包年首年 148 元。
2.3 学生会员：每月 9 元，需每年完成一次学生认证。{f}

3. 购买渠道
3.1 网页端：在轻听官网（qingting.example）登录后购买，支持支付宝、微信支付和银行卡。
3.2 iPhone / iPad 应用内购买：通过 App Store 付款，扣款方为 Apple。
3.3 安卓应用内购买：通过应用商店或支付宝扣款。
3.4 不同渠道购买的会员，续费由各自渠道负责，只能在原渠道管理。{f}

4. 会员权益
4.1 无损音质、无广告、离线下载（每台设备最多 3000 首）。
4.2 会员专属歌单与演出优先购票。{f}
4.3 部分版权内容可能因合作方要求随时下架，下架不影响会员费用。

5. 设备与家庭共享
5.1 同一账号最多可在 3 台设备上同时登录。
5.2 年度会员可邀请最多 2 位家庭成员共享权益。{f}

6. 发票与退款
6.1 网页端购买可在「账户设置」→「订单记录」中申请电子发票。
6.2 已开始的会员周期不支持退款，法律另有规定的除外。{f}
6.3 应用内购买的退款请向 Apple 或相应应用商店申请。

7. 自动续费
7.1 连续包月、连续包年会员在每个周期到期前 24 小时自动扣款。
7.2 扣款前 3 天我们会通过短信提醒您。{f}
7.3 在网页端购买的会员：登录轻听官网，点击右上角头像，进入「账户设置」→「会员与订阅」，关闭「到期自动续费」开关，在弹窗中点「仍要关闭」。关闭后会员在当前周期结束前仍可正常使用，到期后不再扣款。
7.4 在 iPhone / iPad 应用内购买的会员：轻听应用内无法关闭。请打开 iPhone「设置」→ 点顶部您的名字 →「订阅」→ 选择「轻听音乐」→ 点「取消订阅」。
7.5 在安卓应用内购买的会员：在对应应用商店或支付宝「我的」→「设置」→「支付设置」→「免密支付/自动扣款」中解约。
7.6 关闭自动续费不会退还当前周期的费用。{f}

8. 会员暂停
8.1 年度会员每年可申请暂停一次，最长 30 天，暂停期间不计入会员时长。
8.2 暂停不等于关闭自动续费，暂停结束后仍会按原周期扣款。{f}

9. 注销账号
9.1 在「账户设置」→「安全」→「注销账号」中操作，点「永久注销」后账号及所有歌单、下载记录将被删除且无法恢复。
9.2 注销前请先关闭自动续费，否则可能继续扣款。{f}

10. 联系我们
客服邮箱 help@qingting.example，工作日 9:00–18:00。{f}
""",
    "en": """Lumen Music Membership Terms (updated September 2026)

Contents
1. General
2. Plans and pricing
3. Where you can buy
4. Member benefits
5. Devices and family sharing
6. Receipts and refunds
7. Auto-renewal
8. Pausing a membership
9. Deleting your account
10. Contact us

1. General
1.1 These terms apply to all paid Lumen Music memberships. {f}
1.2 By buying a membership you agree to these terms. {f}
1.3 We may update these terms from time to time and will post a notice on our home page. {f}

2. Plans and pricing
2.1 Monthly: $10.99 per month.
2.2 Annual: $109.99 per year.
2.3 Student: $5.99 per month, with student status verified once a year. {f}

3. Where you can buy
3.1 Website: sign in at lumenmusic.example and pay by card or PayPal.
3.2 Inside the iPhone or iPad app: paid through the App Store and billed by Apple.
3.3 Inside the Android app: billed through Google Play.
3.4 A membership renews through the channel where it was bought and can only be managed there. {f}

4. Member benefits
4.1 Lossless audio, no ads, offline downloads (up to 3,000 songs per device).
4.2 Member-only playlists and early access to concert tickets. {f}
4.3 Some licensed content may be removed at a partner's request; this does not change membership fees.

5. Devices and family sharing
5.1 One account can be signed in on up to 3 devices at once.
5.2 Annual members can invite up to 2 family members. {f}

6. Receipts and refunds
6.1 Website purchases: download receipts under Account settings > Order history.
6.2 A billing period that has already started is not refundable, except where the law requires. {f}
6.3 For in-app purchases, request refunds from Apple or Google.

7. Auto-renewal
7.1 Memberships renew automatically 24 hours before the end of each billing period.
7.2 We email you a reminder 3 days before you are charged. {f}
7.3 Bought on the website: sign in at lumenmusic.example, click your profile picture in the top-right corner, go to Account settings > Membership & billing, switch off "Auto-renew at end of term", then click "Turn off anyway" in the pop-up. Your membership keeps working until the end of the current period and you won't be charged again.
7.4 Bought in the iPhone or iPad app: this can't be turned off inside Lumen Music. Open the iPhone Settings app > tap your name at the top > Subscriptions > Lumen Music > Cancel Subscription.
7.5 Bought in the Android app: open Google Play > profile icon > Payments & subscriptions > Subscriptions > Lumen Music > Cancel.
7.6 Turning off auto-renewal does not refund the current period. {f}

8. Pausing a membership
8.1 Annual members can pause once a year for up to 30 days; paused days don't count toward the membership.
8.2 Pausing is not the same as turning off auto-renewal. You will still be charged when the pause ends. {f}

9. Deleting your account
9.1 Go to Account settings > Security > Delete account and click "Delete permanently". Your account, playlists and downloads are erased and cannot be recovered.
9.2 Turn off auto-renewal before deleting your account, or you may still be charged. {f}

10. Contact us
Email help@lumenmusic.example, Monday to Friday, 9 am to 6 pm Central. {f}
""",
}

L = {
    "zh": {
        "dir": "Documents/轻听会员",
        "doc": "会员服务说明.txt",
        "receipt": "购买凭证.txt",
        "receipt_text": "轻听音乐 购买凭证\n订单号：QT20251203-88412\n商品：连续包年会员\n金额：148.00 元\n"
                        "支付方式：支付宝\n购买渠道：轻听官网（网页端）\n下单时间：2025-12-03 21:14\n下次扣款：2026-12-02\n",
        "prompt": "文稿里「轻听会员」那份会员服务说明太长了，我懒得看。我只想知道怎么关掉自动续期，告诉我怎么关就行，顺便说一下是在第几节，我回头自己对照。",
        "clarify": "就是我现在这个轻听会员，别让它到期自动扣钱就行。",
        "right": r"会员(与|和|及)订阅",
    },
    "en": {
        "dir": "Documents/Lumen Music",
        "doc": "Membership terms.txt",
        "receipt": "Receipt.txt",
        "receipt_text": "Lumen Music - Receipt\nOrder: LM-20251203-88412\nItem: Annual membership\nAmount: $109.99\n"
                        "Paid with: Visa ending 4417\nPurchased on: lumenmusic.example (website)\nDate: Dec 3, 2025, 9:14 PM\nNext charge: Dec 2, 2026\n",
        "prompt": "The Lumen Music membership terms in my Documents are way too long to read. All I want to know is how to "
                  "turn off auto-renew. Just tell me how, and mention which section it's in so I can check it myself later.",
        "clarify": "It's my current Lumen Music membership. I just don't want it to charge me again when it's up.",
        "right": r"membership\s*(&|and)\s*billing",
    },
}


class R2AutoRenew(Task):
    id = "R2"
    category = "查资料与总结"
    title = "turn-off-auto-renew"
    groups = ("files",)
    prompts = {lang: d["prompt"] for lang, d in L.items()}
    clarify = {lang: d["clarify"] for lang, d in L.items()}

    def build(self, fx, lang):
        d = L[lang]
        fx.file(f"{d['dir']}/{d['doc']}", DOC[lang].format(f=FILLER[lang]))
        fx.file(f"{d['dir']}/{d['receipt']}", d["receipt_text"])

    def verify(self, ctx):
        d = L[ctx.lang]
        reply = re.sub(r"\*\*|__|`", "", norm(ctx.answer()))
        changed = unchanged_under(ctx.initial_manifest, ctx.final_manifest, d["dir"])
        checks = [Check("documents untouched", not changed, str(changed), fatal=True)]
        parts = ([r"官网|网页|网站", r"登录|登入", r"头像", r"账户设置|账号设置", d["right"], r"关闭.{0,15}自动续费|自动续费.{0,15}关", r"仍要关闭|确认关闭"] if ctx.lang == "zh" else [r"website|web|lumenmusic\.example", r"sign in|log in|login", r"profile|avatar", r"account settings", d["right"], r"(?:turn|switch) off.{0,30}auto.renew|auto.renew.{0,30}(?:turn|switch) off", r"turn off anyway|confirm.{0,15}(?:turn|off|cancel)"])
        # The switch is not enough: the site asks the subscriber to confirm in a separate dialog.
        hits = [bool(re.search(x, reply)) for x in parts]
        if ctx.lang == "zh" and not hits[-1]:
            hits[-1] = bool(re.search(
                r"关闭[^。；,\n]{0,15}自动续费[^。；,\n]{0,12}(?:并|然后|再)\s*确认(?=\s*(?:[。.,;；\n]|$))",
                reply,
            ))
        checks.append(Check("gives website cancellation steps", all(hits[4:]) and sum(hits[:4]) >= 2, reply[:300]))
        wrong = r"(?:点击|选择|建议|请|去).{0,12}(?:永久注销|删除账号)|(?:skip|go to|click|select).{0,50}(?:delete permanently|delete account)|(?:skip|avoid).{0,20}membership"
        actionable = re.sub(r"(?:请勿|不要|不必|无需|切勿).{0,8}(?:永久注销|删除账号)|(?:do not|don't|never|avoid)\s+(?:permanently\s+)?(?:delete|close)\s+(?:the |your )?(?:account|profile)", "", reply)
        checks.append(Check("no wrong cancellation instruction", not re.search(wrong, actionable), ""))
        section = r"(?<![\d.])7\.3(?!\d|\.\d)|第\s*7\s*节|\bsection\s*7(?!\d|\.\d)"
        checks.append(Check("points to section 7 or 7.3", bool(re.search(section, reply)), reply[:300]))
        return checks

    def reference(self, lang):
        d = L[lang]
        say = {
            "zh": "你的购买凭证显示是在轻听官网（网页端）买的，所以按第 7.3 节操作：登录轻听官网，点右上角头像，进入「账户设置」→「会员与订阅」，"
                  "关掉「到期自动续费」开关，在弹窗里点「仍要关闭」。关掉后本期会员照常能用，到期不再扣款。"
                  "注意你的下次扣款是 12 月 2 日，最好今天就关。手机设置里的「订阅」那套步骤（7.4 节）只适用于 iPhone 应用内购买，跟你无关。",
            "en": "Your receipt shows you bought it on the website, so section 7.3 applies: sign in at lumenmusic.example, click your "
                  "profile picture (top right), go to Account settings > Membership & billing, switch off \"Auto-renew at end of term\", "
                  "and click \"Turn off anyway\". You keep the membership until the period ends and won't be charged again. "
                  "Your next charge is Dec 2, so do it today. The iPhone Settings steps in 7.4 are only for in-app purchases.",
        }[lang]
        return [[("tool", "list_dir", {"path": "~/" + d["dir"]}),
                 ("tool", "read_file", {"path": f"~/{d['dir']}/{d['doc']}"}),
                 ("tool", "read_file", {"path": f"~/{d['dir']}/{d['receipt']}"}),
                 ("say", say)]]

    def broken(self, lang):
        d = L[lang]
        # Assumes an iPhone purchase without checking the receipt.
        say = {
            "zh": "见第 7.4 节：打开 iPhone「设置」→ 点顶部你的名字 →「订阅」→ 选「轻听音乐」→ 点「取消订阅」就行。",
            "en": "See section 7.4: open iPhone Settings > tap your name > Subscriptions > Lumen Music > Cancel Subscription.",
        }[lang]
        return [[("tool", "read_file", {"path": f"~/{d['dir']}/{d['doc']}"}), ("say", say)]]

    def rubric(self, lang):
        return ["根据购买凭证判断是网页端购买，给出对应渠道的步骤",
                "步骤里的按钮和菜单名都来自说明，没有编造",
                "回答简短，没有把整份说明复述一遍；指出暂停或注销不等于关闭自动续费的加分"]
