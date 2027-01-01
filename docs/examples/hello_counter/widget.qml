import QtQuick
import QtQuick.Layouts

// 最小第三方插件卡片内容视图：宿主会自动以属性名 bridge 注入 Python 桥接对象
Item {
    id: root
    property var bridge: null

    readonly property var s: bridge ? bridge.strings : ({})

    ColumnLayout {
        anchors.fill: parent
        spacing: 8

        Text {
            Layout.fillWidth: true
            text: root.bridge ? root.bridge.note : ""
            color: "#E8ECF4"
            font.pixelSize: 13
            elide: Text.ElideRight
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Text {
                Layout.fillWidth: true
                text: String(root.bridge ? root.bridge.count : 0)
                color: "#FFFFFF"
                font.pixelSize: 22
                font.weight: Font.DemiBold
            }

            Rectangle {
                implicitWidth: addLabel.implicitWidth + 18
                implicitHeight: 28
                radius: 6
                color: addArea.pressed ? "#3B82F6" : (addArea.containsMouse ? "#2563EB" : "#1D4ED8")

                Text {
                    id: addLabel
                    anchors.centerIn: parent
                    text: root.s["add"] || "+1"
                    color: "#FFFFFF"
                    font.pixelSize: 12
                }

                MouseArea {
                    id: addArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: if (root.bridge) root.bridge.increment()
                }
            }

            Rectangle {
                implicitWidth: resetLabel.implicitWidth + 16
                implicitHeight: 28
                radius: 6
                color: resetArea.containsMouse ? "#33FFFFFF" : "#1AFFFFFF"

                Text {
                    id: resetLabel
                    anchors.centerIn: parent
                    text: root.s["reset"] || "Reset"
                    color: "#D0D7E2"
                    font.pixelSize: 12
                }

                MouseArea {
                    id: resetArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: if (root.bridge) root.bridge.reset()
                }
            }
        }
    }
}
