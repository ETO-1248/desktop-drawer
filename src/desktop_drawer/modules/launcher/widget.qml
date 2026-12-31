import QtQuick

// 官方启动器模块卡片视图（默认 4×2 紧凑圆角方块磁贴，失效目标保留原位并高亮提示）
Item {
    id: root

    property var bridge: null
    property var colors
    property var translations: ({})

    readonly property color inkSoft: colors ? colors.inkSoft : "#94A3B8"
    readonly property color tileBg: colors ? colors.tileBg : "#F21E293B"
    readonly property color tileBgHover: colors ? colors.tileBgHover : "#FF0F172A"
    readonly property color tileBorder: colors ? colors.tileBorder : "#120F172A"
    readonly property color tileInk: colors ? colors.tileInk : "#F8FAFC"
    readonly property color dangerBg: colors ? colors.dangerBg : "#18EF4444"
    readonly property color dangerInk: colors ? colors.dangerInk : "#DC2626"

    readonly property var tileList: bridge ? bridge.tiles : []
    readonly property int cols: bridge ? bridge.columns : 4
    readonly property int rows: Math.max(1, Math.ceil(tileList.length / Math.max(1, cols)))

    function t(key, fallback) {
        if (root.bridge && root.bridge.strings && root.bridge.strings[key] !== undefined)
            return root.bridge.strings[key]
        return fallback
    }

    Item {
        id: launcherWrap
        anchors.fill: parent
        anchors.topMargin: 24
        anchors.leftMargin: 2
        anchors.rightMargin: 2
        clip: true

        readonly property int gap: 8
        readonly property real tileSize: Math.max(
            38,
            Math.min(
                (width - gap * Math.max(0, root.cols - 1)) / Math.max(1, root.cols),
                (height - gap * Math.max(0, root.rows - 1)) / Math.max(1, root.rows)
            )
        )

        Text {
            visible: root.tileList.length === 0
            anchors.centerIn: parent
            text: root.t("launcher.empty", "No shortcuts")
            color: root.inkSoft
            font.pixelSize: 12
        }

        Grid {
            id: launcherGrid
            visible: root.tileList.length > 0
            anchors.centerIn: parent
            columns: root.cols
            spacing: launcherWrap.gap

            Repeater {
                model: root.tileList

                delegate: Rectangle {
                    readonly property bool broken: !modelData.valid

                    width: launcherWrap.tileSize
                    height: launcherWrap.tileSize
                    radius: 12
                    color: broken
                        ? root.dangerBg
                        : (tileMouse.containsMouse ? root.tileBgHover : root.tileBg)
                    border.width: 1
                    border.color: broken ? root.dangerInk : root.tileBorder
                    scale: tileMouse.pressed ? 0.94 : (tileMouse.containsMouse ? 1.03 : 1.0)

                    Behavior on color { ColorAnimation { duration: 120 } }
                    Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

                    Column {
                        anchors.centerIn: parent
                        width: parent.width - 10
                        spacing: 2

                        Text {
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            maximumLineCount: 2
                            elide: Text.ElideRight
                            text: modelData.label
                            color: broken ? root.dangerInk : root.tileInk
                            font.pixelSize: 10
                            font.weight: Font.Medium
                            lineHeight: 1.18
                        }

                        Text {
                            visible: broken
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            text: root.t("launcher.brokenBadge", "Broken")
                            color: root.dangerInk
                            font.pixelSize: 8
                            font.weight: Font.DemiBold
                        }
                    }

                    MouseArea {
                        id: tileMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: broken ? Qt.ArrowCursor : Qt.PointingHandCursor
                        onClicked: {
                            if (!broken && root.bridge)
                                root.bridge.launch(modelData.id)
                        }
                    }
                }
            }
        }
    }
}
