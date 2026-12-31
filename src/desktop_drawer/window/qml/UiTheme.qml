import QtQuick

QtObject {
    id: root

    // 浅色/深色令牌先备好；主题切换入口在总控窗口阶段接入。
    property bool dark: false

    readonly property color cardBg: dark ? "#EB1E293B" : "#F5FFFFFF"
    readonly property color cardBorder: dark ? "#1CFFFFFF" : "#140F172A"
    readonly property color ink: dark ? "#F8FAFC" : "#0F172A"
    readonly property color inkMuted: dark ? "#94A3B8" : "#64748B"
    readonly property color inkSoft: dark ? "#64748B" : "#94A3B8"
    readonly property color accent: dark ? "#60A5FA" : "#2563EB"
    readonly property color accentSoft: dark ? "#3360A5FA" : "#1F2563EB"
    readonly property color tabBg: dark ? "#E01E293B" : "#E0FFFFFF"
    readonly property color cornerBtnBg: dark ? "#F8FAFC" : "#0F172A"
    readonly property color cornerBtnInk: dark ? "#0F172A" : "#FFFFFF"
    readonly property color surfaceSolid: dark ? "#1E293B" : "#FFFFFF"
    readonly property color surfaceSubtle: dark ? "#C20F172A" : "#EBF1F5F9"
    readonly property color tileBg: dark ? "#EB0F172A" : "#111827"
    readonly property color tileInk: "#F8FAFC"
    readonly property color warnBg: dark ? "#2EF59E0B" : "#24F59E0B"
    readonly property color warnInk: dark ? "#FBBF24" : "#B45309"
    readonly property color dangerBg: dark ? "#29F87171" : "#1FEF4444"
    readonly property color dangerInk: dark ? "#F87171" : "#DC2626"
    readonly property color okBg: dark ? "#2934D399" : "#1F10B981"
    readonly property color okInk: dark ? "#34D399" : "#059669"
    readonly property color shadowColor: dark ? "#66000000" : "#240F172A"
    readonly property color panelBg: dark ? "#F21E293B" : "#F7FFFFFF"
    readonly property color panelBorder: dark ? "#33FFFFFF" : "#1A0F172A"
    readonly property color overlay: "#99000000"

    readonly property int cardRadius: 16
    readonly property int cardSpacing: 10
}
