import QtQuick
import RinUI as Rin

// 官方倒计日模块卡片视图（正常前景天数字体 + 加粗事件标题 + 多事件切换）
Item {
    id: root

    property var bridge: null
    property var colors
    property var translations: ({})

    readonly property color ink: colors ? colors.ink : "#0F172A"
    readonly property color inkMuted: colors ? colors.inkMuted : "#475569"
    readonly property color inkSoft: colors ? colors.inkSoft : "#94A3B8"
    readonly property color accent: colors ? colors.accent : "#2563EB"
    readonly property color accentSoft: colors ? colors.accentSoft : "#1A2563EB"
    readonly property color surfaceSubtle: colors ? colors.surfaceSubtle : "#F0F4F8FB"

    Item {
        id: ddayArea
        anchors.fill: parent
        anchors.leftMargin: 22
        anchors.rightMargin: 22

        readonly property int titleSize: Math.max(12, Math.min(20, Math.round(height * 0.19)))
        readonly property int valueSize: Math.max(22, Math.min(52, Math.round(height * 0.42)))
        readonly property int subSize: Math.max(10, Math.min(14, Math.round(height * 0.13)))

        HoverHandler {
            id: ddayHover
        }

        Column {
            anchors.centerIn: parent
            spacing: Math.max(2, Math.round(ddayArea.height * 0.04))

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.bridge ? root.bridge.titleText : ""
                color: root.ink
                font.family: ctrl.effectiveAppFont
                font.pixelSize: ddayArea.titleSize
                font.bold: true
            }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.bridge ? root.bridge.valueText : ""
                color: root.ink
                font.family: ctrl.effectiveAppFont
                font.pixelSize: ddayArea.valueSize
                font.bold: true
                lineHeight: 1.0
            }

            Text {
                visible: text !== ""
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.bridge ? root.bridge.subtitleText : ""
                color: root.inkSoft
                font.family: ctrl.effectiveAppFont
                font.pixelSize: ddayArea.subSize
            }
        }

        // 多事件时，悬停显示轻巧左右切换钮
        Row {
            visible: (root.bridge ? root.bridge.eventCount : 0) > 1
            opacity: ddayHover.hovered ? 1.0 : 0.35
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            spacing: 4

            Behavior on opacity { NumberAnimation { duration: 140 } }

            Rectangle {
                width: 18
                height: 18
                radius: 6
                color: prevMouse.containsMouse ? root.accentSoft : root.surfaceSubtle

                Rin.IconWidget {
                    anchors.centerIn: parent
                    icon: "ic_fluent_chevron_left_20_regular"
                    size: 11
                    color: prevMouse.containsMouse ? root.accent : root.inkMuted
                }
                MouseArea {
                    id: prevMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: if (root.bridge) root.bridge.prevEvent()
                }
            }

            Rectangle {
                width: 18
                height: 18
                radius: 6
                color: nextMouse.containsMouse ? root.accentSoft : root.surfaceSubtle

                Rin.IconWidget {
                    anchors.centerIn: parent
                    icon: "ic_fluent_chevron_right_20_regular"
                    size: 11
                    color: nextMouse.containsMouse ? root.accent : root.inkMuted
                }
                MouseArea {
                    id: nextMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: if (root.bridge) root.bridge.nextEvent()
                }
            }
        }
    }
}
