import QtQuick

// 官方时间日期模块卡片视图（由 CardShell Loader 注入 bridge / colors / translations）
Item {
    id: root

    property var bridge: null
    property var colors
    property var translations: ({})

    readonly property color ink: colors ? colors.ink : "#0F172A"
    readonly property color inkMuted: colors ? colors.inkMuted : "#475569"

    readonly property string alignMode: bridge ? bridge.alignment : "right"
    readonly property bool showSeconds: bridge ? bridge.showSeconds : false
    readonly property bool showYearMonth: bridge ? bridge.showYearMonth : true
    readonly property bool showLunar: bridge ? (bridge.showLunar && bridge.lunarText !== "") : false
    readonly property bool showDateWeek: bridge ? bridge.showDateWeek : true
    readonly property bool showBottomRow: showLunar || showDateWeek

    Item {
        id: clockArea
        anchors.fill: parent
        anchors.leftMargin: root.alignMode === "center" ? 24 : 4
        anchors.rightMargin: 24

        readonly property int ymSize: Math.max(13, Math.min(22, Math.round(height * 0.165)))
        readonly property int rawTimeSize: Math.max(30, Math.min(60, Math.round(height * 0.42)))
        // 显示秒数（HH:mm:ss）或 12 小时制附带 AM/PM 时按可用宽度收敛字号，防止横向溢出
        readonly property int maxWidthTimeSize: root.showSeconds
            ? Math.max(24, Math.floor(width * 0.185))
            : Math.max(28, Math.floor(width * 0.28))
        readonly property int timeSize: Math.min(rawTimeSize, maxWidthTimeSize)
        readonly property int ampmSize: Math.max(11, Math.min(18, Math.round(timeSize * 0.34)))
        readonly property int dateSize: Math.max(15, Math.min(25, Math.round(height * 0.185)))
        readonly property int lunarSize: Math.max(11, Math.min(16, Math.round(height * 0.125)))

        Column {
            id: stackCol
            anchors.verticalCenter: parent.verticalCenter
            anchors.right: root.alignMode === "right" ? parent.right : undefined
            anchors.left: root.alignMode === "left" ? parent.left : undefined
            anchors.horizontalCenter: root.alignMode === "center" ? parent.horizontalCenter : undefined
            spacing: 2

            Text {
                visible: root.showYearMonth
                anchors.right: root.alignMode === "right" ? parent.right : undefined
                anchors.left: root.alignMode === "left" ? parent.left : undefined
                anchors.horizontalCenter: root.alignMode === "center" ? parent.horizontalCenter : undefined
                text: root.bridge ? root.bridge.yearMonth : ""
                color: root.inkMuted
                font.pixelSize: clockArea.ymSize
                font.weight: Font.Normal
                font.letterSpacing: 0.4
            }

            Row {
                anchors.right: root.alignMode === "right" ? parent.right : undefined
                anchors.left: root.alignMode === "left" ? parent.left : undefined
                anchors.horizontalCenter: root.alignMode === "center" ? parent.horizontalCenter : undefined
                spacing: 6

                Text {
                    visible: text !== ""
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: Math.max(3, Math.round(clockArea.timeSize * 0.1))
                    text: root.bridge ? root.bridge.ampmText : ""
                    color: root.inkMuted
                    font.pixelSize: clockArea.ampmSize
                    font.weight: Font.Medium
                }

                Text {
                    anchors.bottom: parent.bottom
                    text: root.bridge ? root.bridge.timeText : ""
                    color: root.ink
                    font.pixelSize: clockArea.timeSize
                    font.weight: Font.Medium
                    font.letterSpacing: 0.8
                    lineHeight: 0.96
                }
            }

            Row {
                visible: root.showBottomRow
                anchors.right: root.alignMode === "right" ? parent.right : undefined
                anchors.left: root.alignMode === "left" ? parent.left : undefined
                anchors.horizontalCenter: root.alignMode === "center" ? parent.horizontalCenter : undefined
                spacing: 12

                Text {
                    visible: root.showLunar
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 2
                    text: root.bridge ? root.bridge.lunarText : ""
                    color: root.inkMuted
                    font.pixelSize: clockArea.lunarSize
                    font.weight: Font.Normal
                }

                Text {
                    visible: root.showDateWeek
                    anchors.bottom: parent.bottom
                    text: root.bridge ? root.bridge.dateWeekText : ""
                    color: root.ink
                    font.pixelSize: clockArea.dateSize
                    font.weight: Font.Normal
                    font.letterSpacing: 0.3
                }
            }
        }
    }
}
