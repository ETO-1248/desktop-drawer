import QtQuick

QtObject {
    id: root

    property bool dark: false
    property real drawerOpacity: 0.92
    property string customBaseColor: ""

    readonly property color _baseCardColor: customBaseColor !== ""
        ? Qt.color(customBaseColor)
        : Qt.color(dark ? "#192231" : "#FFFFFF")

    // 卡片与浮层表面（支持自定义透明度与预设/自定义底色）
    readonly property color cardBg: Qt.alpha(_baseCardColor, drawerOpacity)
    readonly property color cardBgHover: Qt.alpha(_baseCardColor, Math.min(1.0, drawerOpacity + 0.05))
    readonly property color cardBorder: dark ? "#24FFFFFF" : "#160F172A"
    readonly property color cardInnerHighlight: dark ? "#16FFFFFF" : "#99FFFFFF"

    // 文本层级
    readonly property color ink: dark ? "#F8FAFC" : "#0F172A"
    readonly property color inkMuted: dark ? "#94A3B8" : "#475569"
    readonly property color inkSoft: dark ? "#64748B" : "#94A3B8"

    // 强调色与语义状态
    readonly property color accent: dark ? "#60A5FA" : "#2563EB"
    readonly property color accentSoft: dark ? "#2E60A5FA" : "#1A2563EB"
    readonly property color accentBorder: dark ? "#6660A5FA" : "#442563EB"

    // 收起态右边缘标签与右上角收起钮（随深浅模式与自定义底色同步）
    readonly property color tabBg: Qt.alpha(_baseCardColor, Math.min(1.0, drawerOpacity + 0.02))
    readonly property color tabBgHover: Qt.alpha(_baseCardColor, Math.min(1.0, drawerOpacity + 0.08))
    readonly property color cornerBtnBg: dark ? "#EB2C3B52" : "#E6E2E8F0"
    readonly property color cornerBtnHover: dark ? "#FF3B4E6B" : "#FFCBD5E1"
    readonly property color cornerBtnBorder: dark ? "#32FFFFFF" : "#260F172A"
    readonly property color cornerBtnInk: dark ? "#F1F5F9" : "#334155"

    // 次级表面与控件容器
    readonly property color surfaceSolid: dark ? "#1E293B" : "#FFFFFF"
    readonly property color surfaceSubtle: dark ? "#CC0F172A" : "#F0F4F8FB"
    readonly property color surfaceInset: dark ? "#990B1220" : "#CCF1F5F9"
    readonly property color divider: dark ? "#1AFFFFFF" : "#120F172A"

    // 启动器磁贴（随深浅模式自适应）
    readonly property color tileBg: dark ? "#F00F172A" : "#EEF1F5F9"
    readonly property color tileBgHover: dark ? "#FF1E293B" : "#FFE2E8F0"
    readonly property color tileBorder: dark ? "#1EFFFFFF" : "#180F172A"
    readonly property color tileInk: dark ? "#F8FAFC" : "#0F172A"

    // 状态提示
    readonly property color warnBg: dark ? "#30F59E0B" : "#20F59E0B"
    readonly property color warnBorder: dark ? "#55FBBF24" : "#40D97706"
    readonly property color warnInk: dark ? "#FBBF24" : "#B45309"
    readonly property color dangerBg: dark ? "#29F87171" : "#18EF4444"
    readonly property color dangerInk: dark ? "#F87171" : "#DC2626"
    readonly property color okBg: dark ? "#2634D399" : "#1A10B981"
    readonly property color okInk: dark ? "#34D399" : "#059669"

    // 分层阴影（无 Qt5Compat 着色器依赖，双层柔和叠加）
    readonly property color shadowColor: dark ? "#40000000" : "#180F172A"
    readonly property color shadowAmbient: dark ? "#24000000" : "#0C0F172A"

    // 总控大面板
    readonly property color panelBg: dark ? "#F5151E2E" : "#FAFFFFFF"
    readonly property color panelBorder: dark ? "#28FFFFFF" : "#1A0F172A"
    readonly property color overlay: dark ? "#A6020617" : "#660F172A"

    readonly property int cardRadius: 20
    readonly property int cardSpacing: 10
}
