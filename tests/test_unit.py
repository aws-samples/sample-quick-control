"""单元测试:纯函数逻辑,不需要真机在跑。
覆盖 chrome_as.py 的映射表/常量、web_urls 的 URL 约定、quick_ctl 的界面映射。
web_ensure 的测试在 test_web_ensure.py(它是本机专属实现,公开版有自己的一份)。
演示剧本测试已随 demo.py 迁到 PPT repo。"""
import os
import sys

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, SCRIPTS)

import chrome_as  # noqa: E402


# ---------- chrome_as:_as_string 是 v1.x AppleScript 遗留纯函数 ----------
# CDP 实现不再调用它,保留是为了这几项断言(以及记录当年的转义规则)。

def test_as_string_escapes_quotes():
    assert chrome_as._as_string('say "hi"') == '"say \\"hi\\""'

def test_as_string_escapes_backslash():
    assert chrome_as._as_string('a\\b') == '"a\\\\b"'

def test_as_string_wraps_plain():
    assert chrome_as._as_string("库") == '"库"'


# ---------- chrome_as:网页版 13 区别名映射 ----------

def test_area_alias_english():
    assert chrome_as.AREA_ALIAS["spaces"] == "spaces"
    assert chrome_as.AREA_ALIAS["dashboards"] == "dashboards"

def test_area_alias_chinese():
    assert chrome_as.AREA_ALIAS["空间"] == "spaces"
    assert chrome_as.AREA_ALIAS["控制面板"] == "dashboards"
    assert chrome_as.AREA_ALIAS["流程"] == "customize?tab=flows"   # 2026-12 改版:流程并入「自定义」
    assert chrome_as.AREA_ALIAS["我的内容"] == "library"            # 改名为「资料库」

def test_area_alias_covers_all_areas():
    # 每个规范区名都能解析,且两两落到不同页面(重名 = 两个区其实打开同一页)
    slugs = [chrome_as.AREA_ALIAS[k] for k in chrome_as.AREAS]
    assert len(set(slugs)) == len(chrome_as.AREAS) == 17
    assert chrome_as.AREA_ALIAS["信息流"] == "feed"
    assert chrome_as.AREA_ALIAS["例程"] == "routines"


# ---------- chrome_as:视图/筛选/分页 映射表存在且非空 ----------

def test_view_map_has_modes():
    for m in ("grid", "list", "table", "card"):
        assert m in chrome_as._VIEW_MAP and chrome_as._VIEW_MAP[m]

def test_filter_map_scopes():
    # 2026-12 新版标签是英文(Owned by you),旧版中文留作后备;值必须是候选列表(见 _first_click)
    assert chrome_as._FILTER_MAP["mine"][0] == "Owned by you" and "由我创建" in chrome_as._FILTER_MAP["mine"]
    assert "全部" in chrome_as._FILTER_MAP["all"]

def test_page_map_directions():
    for d in ("first", "prev", "next", "last"):
        assert d in chrome_as._PAGE_MAP


# ---------- chrome_as:CDP 相关常量与 URL 拼装 ----------

def test_web_base_is_quicksight():
    assert chrome_as.WEB_BASE.startswith("https://")
    assert "quicksight.aws.amazon.com" in chrome_as.WEB_BASE
    assert chrome_as.WEB_BASE.endswith("/"), "WEB_BASE 需以 / 结尾才能直接拼 slug"


def test_area_url_composition():
    """goto 的 URL = WEB_BASE + slug,别名解析后拼装必须合法。"""
    for alias, slug in (("空间", "spaces"), ("dashboards", "dashboards"),
                        ("shared", "folders/shared")):
        assert chrome_as.AREA_ALIAS[alias] == slug
        assert chrome_as.WEB_BASE + slug == f"{chrome_as.WEB_BASE}{slug}"


def test_cdp_endpoint_uses_loopback():
    """CDP 只连本机回环 —— 不应向外暴露/连接远端调试端口。"""
    assert chrome_as.CDP.startswith("http://127.0.0.1:")
    assert chrome_as.PORT == os.environ.get("QUICK_WEB_CDP_PORT", "9445")


def test_click_selector_covers_interactive_roles():
    sel = chrome_as.CLICK_SEL
    for part in ("button", "[role=button]", "a[href]", "[role=tab]", "[role=menuitem]"):
        assert part in sel


# ---------- quick_ctl:2026-12 桌面端改版的界面映射(真机 2026-12-15) ----------
import quick_ctl  # noqa: E402


def test_nav_label_maps_old_names_onto_new_sidebar():
    # 调用方(脚本、旧文档)还在用旧名 —— 每个旧名都必须落到新版左栏真实存在的按钮
    for old in ("New chat", "Activity feed", "My stuff", "Agents & skills"):
        assert quick_ctl.nav_label(old) in quick_ctl.NAV_LABELS, old
    assert quick_ctl.nav_label("Activity feed") == "Feed"
    assert quick_ctl.nav_label("Routines") == "Routines"   # 新名原样


def test_setting_route_refuses_to_guess_missing_entries():
    # 旧 Customization 页已拆散(个性化命令各自去 Settings 子页)⇒ 作为 settings 的子页名必须是 None
    # (调用方退 EXIT_MOVED),而不是猜一个去点
    assert quick_ctl.setting_route("Customization") is None
    assert quick_ctl.setting_route("My context") == ("menu", "My context")
    assert quick_ctl.setting_route("Capabilities") == ("button", "Manage data sources and connections")
    assert quick_ctl.EXIT_MOVED not in (0, 1, 2)


# ---------- web_urls:URL 约定的唯一来源 ----------
import web_urls  # noqa: E402


def test_web_urls_urls_compose_from_one_root():
    assert web_urls.WEB_BASE.endswith("/start/")
    assert web_urls.APPS_BASE == web_urls.ACCOUNT_ROOT + "apps"
    assert web_urls.SPACES_BASE.endswith("/spaces/")
    assert chrome_as.WEB_BASE == web_urls.WEB_BASE      # 不许再出现第二份


def test_web_urls_rel_hides_account_segment():
    u = web_urls.APPS_BASE + "/abc/edit"
    assert web_urls.rel(u) == "apps/abc/edit"
    assert web_urls.ACCOUNT not in web_urls.rel(web_urls.WEB_BASE + "feed")
    assert web_urls.rel("https://elsewhere/x") == "https://elsewhere/x"   # 非本账户 URL 原样


# ---------- chrome_as:App 写命令按 id 精确定位(2026-12-15) ----------

def test_app_ids_in_dedupes_in_order():
    a, b = "11111111-2222-4333-8444-555555555555", "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
    html = f'<a href="/apps/{a}/view">x</a><a href="/apps/{b}/edit"></a><a href="/apps/{a}/edit"></a>'
    assert chrome_as.app_ids_in(html) == [a, b]
    assert chrome_as.app_ids_in("") == []


def test_need_app_rejects_missing_or_malformed_id(capsys):
    import pytest
    good = "11111111-2222-4333-8444-555555555555"
    assert chrome_as.need_app(["发布", "--app", good.upper()]) == good
    for bad in ([], ["--app"], ["--app", "abc"], ["--app", good + "0"], ["--app", "../" + good]):
        with pytest.raises(SystemExit) as e:
            chrome_as.need_app(bad)
        assert e.value.code == 2, bad


# ---------- quick_ctl:个性化 / 模型命令的参数对齐(2026-12-16 真机重新定位入口) ----------

def test_nav_name_re_accepts_unread_badge_but_not_other_buttons():
    # 有未读时左栏按钮叫「Feed 1 1 unread」—— 精确匹配「Feed」会等满 30s 超时(真机)。search:与 Playwright 同语义
    r = quick_ctl.nav_name_re("Feed")
    assert r.search("Feed") and r.search("Feed 1 1 unread") and r.search("Feed 12 unread")
    for other in ("Feedback", "Feed settings", "Close feed", "My Feed"):
        assert not r.search(other), other


def test_pick_choice_exact_then_unique_prefix():
    pc = quick_ctl.pick_choice
    assert pc("dark", quick_ctl.THEMES) == "Dark"
    assert pc("Sys", quick_ctl.THEMES) == "System"
    assert pc("google", quick_ctl.BROWSERS) == "Google Chrome"
    assert pc("outlook", ["Outlook", "Outlook Calendar"]) == "Outlook"      # 完全相等优先于前缀
    assert pc("outlook cal", ["Outlook", "Outlook Calendar"]) == "Outlook Calendar"


def test_pick_choice_refuses_ambiguous_substring_and_empty():
    pc = quick_ctl.pick_choice
    assert pc("out", ["Outlook", "Outlook Calendar"]) is None               # 前缀有歧义
    assert pc("chrome", quick_ctl.BROWSERS) is None                         # 子串不算:不猜
    assert pc("default", quick_ctl.BROWSERS) is None
    assert pc("", quick_ctl.THEMES) is None and pc("  ", quick_ctl.THEMES) is None
    assert pc("purple", quick_ctl.THEMES) is None


def test_choice_name_re_anchors_at_start():
    # 发送键的单选项名带说明:「Enter Press Enter to send…」;「Enter」不能命中「⌘ Enter …」。
    # 用 search:Playwright 按「名字里搜得到」判定,用 match 测会自带开头锚定、测不出锚点丢失(变异 M23 曾因此不红)
    r = quick_ctl.choice_name_re("Enter")
    assert r.search("Enter Press Enter to send, Shift+Enter for new line") and r.search("Enter")
    assert not r.search("⌘ Enter Press ⌘+Enter to send") and not r.search("Enterprise")
    assert quick_ctl.choice_name_re("System").search("System")


def test_send_keys_and_effort_alias_map_onto_ui_labels():
    assert set(quick_ctl.SEND_KEYS.values()) == {"Enter", "⌘ Enter", "⌃ Enter"}
    assert quick_ctl.EFFORT_ALIAS["med"] in quick_ctl.EFFORTS             # 旧写法 Med 仍可用
    assert set(quick_ctl.SETTINGS_TABS) == {"account", "appearance", "chat", "general", "advanced"}


def test_need_choice_exits_2_and_lists_choices(capsys):
    import pytest
    with pytest.raises(SystemExit) as e:
        quick_ctl.need_choice("purple", quick_ctl.THEMES, "颜色模式")
    assert e.value.code == 2
    assert "Light | Dark | System" in capsys.readouterr().err
    assert quick_ctl.need_choice("light", quick_ctl.THEMES, "颜色模式") == "Light"


def test_removed_settings_exit_moved_not_guess():
    # 新版没有 feed 频率 / Clear all data:必须退 4,不能去点别的东西(Clear feed 是另一回事)
    import pytest
    for fn, args in ((quick_ctl.set_feed_interval, ("Every hour",)), (quick_ctl.clear_all_data, ())):
        with pytest.raises(SystemExit) as e:
            fn(*args)
        assert e.value.code == quick_ctl.EXIT_MOVED
