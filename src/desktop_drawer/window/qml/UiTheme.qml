import QtQuick

QtObject {
    id: root

    property bool dark: false
    property real drawerOpacity: 0.92
    property string customBaseColor: ""

    readonly property color _baseCardColor: customBaseColor !== ""
        ? Qt.color(customBaseColor)
        : Qt.color(dark ? "#192231" : "#FFFFFF")

    // 按有效底色的感知亮度自动决定抽屉内部文字/控件深浅（深底浅字、浅底深字）
    readonly property real _baseLuminance: 0.299 * _baseCardColor.r + 0.587 * _baseCardColor.g + 0.114 * _baseCardColor.b
    readonly property bool surfaceDark: customBaseColor !== "" ? (_baseLuminance < 0.55) : dark

    // 卡片与浮层表面（支持自定义透明度与预设/自定义底色）
    readonly property color cardBg: Qt.alpha(_baseCardColor, drawerOpacity)
    readonly property color cardBgHover: Qt.alpha(_baseCardColor, Math.min(1.0, drawerOpacity + 0.05))
    readonly property color cardBorder: surfaceDark ? "#26FFFFFF" : "#180F172A"
    readonly property color cardInnerHighlight: surfaceDark ? "#18FFFFFF" : "#99FFFFFF"

    // 文本层级（自动随抽屉底色深浅切换）
    readonly property color ink: surfaceDark ? "#F8FAFC" : "#0F172A"
    readonly property color inkMuted: surfaceDark ? "#CBD5E1" : "#475569"
    readonly property color inkSoft: surfaceDark ? "#94A3B8" : "#64748B"

    // 强调色与语义状态
    readonly property color accent: surfaceDark ? "#60A5FA" : "#2563EB"
    readonly property color accentSoft: surfaceDark ? "#2E60A5FA" : "#1A2563EB"
    readonly property color accentBorder: surfaceDark ? "#6660A5FA" : "#442563EB"

    // 收起态右边缘标签与右上角收起钮（随底色深浅与自定义底色同步）
    readonly property color tabBg: Qt.alpha(_baseCardColor, Math.min(1.0, drawerOpacity + 0.02))
    readonly property color tabBgHover: Qt.alpha(_baseCardColor, Math.min(1.0, drawerOpacity + 0.08))
    readonly property color cornerBtnBg: surfaceDark ? "#EB2C3B52" : "#E6E2E8F0"
    readonly property color cornerBtnHover: surfaceDark ? "#FF3B4E6B" : "#FFCBD5E1"
    readonly property color cornerBtnBorder: surfaceDark ? "#32FFFFFF" : "#260F172A"
    readonly property color cornerBtnInk: surfaceDark ? "#F1F5F9" : "#334155"

    // 次级表面与控件容器
    readonly property color surfaceSolid: surfaceDark ? "#1E293B" : "#FFFFFF"
    readonly property color surfaceSubtle: surfaceDark ? "#CC0F172A" : "#E6F4F8FB"
    readonly property color surfaceInset: surfaceDark ? "#990B1220" : "#CCF1F5F9"
    readonly property color divider: surfaceDark ? "#1EFFFFFF" : "#140F172A"

    // 启动器磁贴（随底色深浅自适应）
    readonly property color tileBg: surfaceDark ? "#D90F172A" : "#D9F1F5F9"
    readonly property color tileBgHover: surfaceDark ? "#F21E293B" : "#F2E2E8F0"
    readonly property color tileBorder: surfaceDark ? "#22FFFFFF" : "#1A0F172A"
    readonly property color tileInk: surfaceDark ? "#F8FAFC" : "#0F172A"

    // 状态提示
    readonly property color warnBg: surfaceDark ? "#30F59E0B" : "#20F59E0B"
    readonly property color warnBorder: surfaceDark ? "#55FBBF24" : "#40D97706"
    readonly property color warnInk: surfaceDark ? "#FBBF24" : "#B45309"
    readonly property color dangerBg: surfaceDark ? "#29F87171" : "#18EF4444"
    readonly property color dangerInk: surfaceDark ? "#F87171" : "#DC2626"
    readonly property color okBg: surfaceDark ? "#2634D399" : "#1A10B981"
    readonly property color okInk: surfaceDark ? "#34D399" : "#059669"

    // 分层阴影（无 Qt5Compat 着色器依赖，双层柔和叠加）
    readonly property color shadowColor: surfaceDark ? "#40000000" : "#180F172A"
    readonly property color shadowAmbient: surfaceDark ? "#24000000" : "#0C0F172A"

    // 总控大面板
    readonly property color panelBg: dark ? "#F5151E2E" : "#FAFFFFFF"
    readonly property color panelBorder: dark ? "#28FFFFFF" : "#1A0F172A"
    readonly property color overlay: dark ? "#A6020617" : "#660F172A"

    readonly property int cardRadius: 20
    readonly property int cardSpacing: 10
}
