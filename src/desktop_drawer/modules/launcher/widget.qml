import QtQuick
import RinUI as Rin

// 官方启动器模块卡片视图（手机应用文件夹风格：原文件图标 + 桌面拖入固定 + 按住拖动跨图标排序/移除 + 单/双击打开）
Item {
    id: root

    property var bridge: null
    property var colors
    property var translations: ({})

    readonly property color ink: colors ? colors.ink : "#0F172A"
    readonly property color inkSoft: colors ? colors.inkSoft : "#94A3B8"
    readonly property color accent: colors ? colors.accent : "#2563EB"
    readonly property color accentSoft: colors ? colors.accentSoft : "#1A2563EB"
    readonly property color tileBg: colors ? colors.tileBg : "#F21E293B"
    readonly property color tileBgHover: colors ? colors.tileBgHover : "#FF0F172A"
    readonly property color tileBorder: colors ? colors.tileBorder : "#120F172A"
    readonly property color tileInk: colors ? colors.tileInk : "#F8FAFC"
    readonly property color dangerBg: colors ? colors.dangerBg : "#28EF4444"
    readonly property color dangerInk: colors ? colors.dangerInk : "#DC2626"

    readonly property var tileList: bridge ? bridge.tiles : []
    readonly property int cols: bridge ? bridge.columns : 4
    readonly property string openTrigger: bridge ? bridge.openTrigger : "single"
    readonly property int rows: Math.max(1, Math.ceil(tileList.length / Math.max(1, cols)))

    // 供 CardShell 读取：拖拽磁贴期间暂停卡片右滑收起手势
    readonly property bool draggingActive: dragSourceIndex >= 0

    // 拖拽状态（跨行跨图标重排或拖出移除）
    property int dragSourceIndex: -1
    property string dragItemId: ""
    property string dragItemLabel: ""
    property string dragItemIconUrl: ""
    property string dragItemFallbackIcon: "ic_fluent_apps_20_regular"
    property real dragGhostX: 0
    property real dragGhostY: 0
    property bool overRemoveZone: false
    property int hoverTargetIndex: -1

    function t(key, fallback) {
        if (root.bridge && root.bridge.strings && root.bridge.strings[key] !== undefined)
            return root.bridge.strings[key]
        return fallback
    }

    function beginTileDrag(idx, data, tileObj, mouseX, mouseY) {
        var pt = tileObj.mapToItem(launcherWrap, mouseX, mouseY)
        dragSourceIndex = idx
        dragItemId = data.id
        dragItemLabel = data.label
        dragItemIconUrl = data.iconUrl
        dragItemFallbackIcon = data.fallbackIcon
        dragGhostX = pt.x - tileObj.width / 2
        dragGhostY = pt.y - tileObj.height / 2
        updateDragTarget(pt.x, pt.y)
    }

    function updateDragTarget(px, py) {
        // 拖出卡片范围或落在底部红色移除条即判定为移除
        if (px < -10 || px > launcherWrap.width + 10 || py < -10 || py > launcherWrap.height - 28) {
            overRemoveZone = true
            hoverTargetIndex = -1
            return
        }
        overRemoveZone = false
        var total = root.tileList.length
        if (total <= 0) {
            hoverTargetIndex = -1
            return
        }
        // 使用 mapToItem 精确转换到 launcherGrid 坐标系，确保跨行跨图标命中准确
        var gridPt = launcherWrap.mapToItem(launcherGrid, px, py)
        var stride = launcherWrap.tileSize + launcherWrap.gap
        if (stride <= 0) {
            hoverTargetIndex = -1
            return
        }
        var c = Math.max(0, Math.min(root.cols - 1, Math.floor((gridPt.x + launcherWrap.gap * 0.5) / stride)))
        var r = Math.max(0, Math.floor((gridPt.y + launcherWrap.gap * 0.5) / stride))
        hoverTargetIndex = Math.max(0, Math.min(total - 1, r * root.cols + c))
    }

    function finishTileDrag() {
        var srcIdx = dragSourceIndex
        var srcId = dragItemId
        var rm = overRemoveZone
        var dstIdx = hoverTargetIndex
        dragSourceIndex = -1
        dragItemId = ""
        overRemoveZone = false
        hoverTargetIndex = -1
        if (!root.bridge || srcIdx < 0)
            return
        if (rm && srcId !== "") {
            root.bridge.removeById(srcId, true)
        } else if (dstIdx >= 0 && dstIdx !== srcIdx) {
            root.bridge.moveItemTo(srcIdx, dstIdx, true)
        }
    }

    function cancelTileDrag() {
        dragSourceIndex = -1
        dragItemId = ""
        overRemoveZone = false
        hoverTargetIndex = -1
    }

    Item {
        id: launcherWrap
        anchors.fill: parent
        anchors.topMargin: 24
        anchors.leftMargin: 2
        anchors.rightMargin: 2
        clip: true

        readonly property int gap: 8
        readonly property real availableHeight: root.dragSourceIndex >= 0 ? Math.max(48, height - 30) : height
        readonly property real tileSize: Math.max(
            42,
            Math.min(
                (width - gap * Math.max(0, root.cols - 1)) / Math.max(1, root.cols),
                (availableHeight - gap * Math.max(0, root.rows - 1)) / Math.max(1, root.rows)
            )
        )

        // 接收 Windows 桌面/资源管理器拖入的文件、快捷方式或文件夹
        DropArea {
            id: externalDropArea
            anchors.fill: parent
            onEntered: (drag) => {
                if (drag.hasUrls)
                    drag.accept(Qt.CopyAction)
                else
                    drag.accepted = false
            }
            onDropped: (drop) => {
                if (drop.hasUrls && root.bridge) {
                    root.bridge.addDroppedUrls(drop.urls, true)
                    drop.acceptProposedAction()
                }
            }
        }

        Text {
            visible: root.tileList.length === 0 && !externalDropArea.containsDrag
            anchors.centerIn: parent
            width: parent.width - 16
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: root.t("launcher.empty", "Drag desktop icons here to pin")
            color: root.inkSoft
            font.family: ctrl.effectiveAppFont
            font.pixelSize: 12
        }

        Grid {
            id: launcherGrid
            visible: root.tileList.length > 0
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: root.dragSourceIndex >= 0 ? -14 : 0
            columns: root.cols
            spacing: launcherWrap.gap

            Repeater {
                model: root.tileList

                delegate: Rectangle {
                    id: tileItem
                    readonly property bool broken: !modelData.valid
                    readonly property bool isBeingDragged: root.dragSourceIndex === index
                    readonly property bool isDropTarget: root.dragSourceIndex >= 0 && root.hoverTargetIndex === index && !isBeingDragged

                    width: launcherWrap.tileSize
                    height: launcherWrap.tileSize
                    radius: 12
                    opacity: isBeingDragged ? 0.32 : 1.0
                    color: broken
                        ? root.dangerBg
                        : (isDropTarget ? root.accentSoft : (tileMouse.containsMouse ? root.tileBgHover : root.tileBg))
                    border.width: isDropTarget ? 2 : 1
                    border.color: isDropTarget ? root.accent : (broken ? root.dangerInk : root.tileBorder)
                    scale: tileMouse.pressed && root.dragSourceIndex < 0 ? 0.93 : (tileMouse.containsMouse && root.dragSourceIndex < 0 ? 1.03 : 1.0)

                    Behavior on color { ColorAnimation { duration: 120 } }
                    Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

                    Column {
                        anchors.centerIn: parent
                        width: parent.width - 8
                        spacing: 3

                        Item {
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: Math.max(20, Math.min(30, Math.round(tileItem.width * 0.44)))
                            height: width

                            Image {
                                anchors.fill: parent
                                visible: modelData.iconUrl !== "" && status === Image.Ready
                                source: modelData.iconUrl
                                fillMode: Image.PreserveAspectFit
                                smooth: true
                                mipmap: true
                                asynchronous: true
                            }

                            Rin.IconWidget {
                                anchors.centerIn: parent
                                visible: modelData.iconUrl === ""
                                icon: modelData.fallbackIcon
                                size: Math.max(16, Math.round(parent.width * 0.78))
                                color: broken ? root.dangerInk : root.tileInk
                            }
                        }

                        Text {
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.NoWrap
                            elide: Text.ElideRight
                            text: modelData.label
                            color: broken ? root.dangerInk : root.tileInk
                            font.family: ctrl.effectiveAppFont
                            font.pixelSize: 10
                            font.weight: Font.Medium
                        }
                    }

                    MouseArea {
                        id: tileMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        preventStealing: true
                        pressAndHoldInterval: 130
                        cursorShape: root.dragSourceIndex >= 0
                            ? Qt.ClosedHandCursor
                            : (broken ? Qt.ArrowCursor : Qt.PointingHandCursor)

                        property real pressOriginX: 0
                        property real pressOriginY: 0
                        property bool blockNextClick: false

                        onPressed: (mouse) => {
                            pressOriginX = mouse.x
                            pressOriginY = mouse.y
                            blockNextClick = false
                        }

                        onPressAndHold: (mouse) => {
                            if (root.dragSourceIndex < 0) {
                                blockNextClick = true
                                root.beginTileDrag(index, modelData, tileItem, mouse.x, mouse.y)
                            }
                        }

                        onPositionChanged: (mouse) => {
                            if (!pressed)
                                return
                            if (root.dragSourceIndex < 0) {
                                var dx = mouse.x - pressOriginX
                                var dy = mouse.y - pressOriginY
                                if (dx * dx + dy * dy >= 64) {
                                    blockNextClick = true
                                    root.beginTileDrag(index, modelData, tileItem, mouse.x, mouse.y)
                                }
                            }
                            if (root.dragSourceIndex === index) {
                                var pt = tileItem.mapToItem(launcherWrap, mouse.x, mouse.y)
                                root.dragGhostX = pt.x - tileItem.width / 2
                                root.dragGhostY = pt.y - tileItem.height / 2
                                root.updateDragTarget(pt.x, pt.y)
                            }
                        }

                        onReleased: {
                            if (root.dragSourceIndex === index)
                                root.finishTileDrag()
                        }

                        onCanceled: {
                            if (root.dragSourceIndex === index)
                                root.cancelTileDrag()
                        }

                        onClicked: {
                            if (blockNextClick) {
                                blockNextClick = false
                                return
                            }
                            if (root.dragSourceIndex >= 0 || broken || !root.bridge)
                                return
                            if (root.openTrigger === "single")
                                root.bridge.launch(modelData.id)
                        }

                        onDoubleClicked: {
                            if (blockNextClick) {
                                blockNextClick = false
                                return
                            }
                            if (root.dragSourceIndex >= 0 || broken || !root.bridge)
                                return
                            if (root.openTrigger === "double")
                                root.bridge.launch(modelData.id)
                        }
                    }
                }
            }
        }

        // 拖动时的悬浮图标幽灵
        Rectangle {
            visible: root.dragSourceIndex >= 0
            x: root.dragGhostX
            y: root.dragGhostY
            width: launcherWrap.tileSize
            height: launcherWrap.tileSize
            radius: 12
            z: 20
            color: root.overRemoveZone ? root.dangerBg : root.tileBgHover
            border.width: 2
            border.color: root.overRemoveZone ? root.dangerInk : root.accent
            scale: 1.06
            opacity: 0.92

            Column {
                anchors.centerIn: parent
                width: parent.width - 8
                spacing: 3

                Item {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.max(20, Math.min(30, Math.round(parent.width * 0.52)))
                    height: width

                    Image {
                        anchors.fill: parent
                        visible: root.dragItemIconUrl !== ""
                        source: root.dragItemIconUrl
                        fillMode: Image.PreserveAspectFit
                        smooth: true
                    }

                    Rin.IconWidget {
                        anchors.centerIn: parent
                        visible: root.dragItemIconUrl === ""
                        icon: root.dragItemFallbackIcon
                        size: 18
                        color: root.tileInk
                    }
                }

                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: root.dragItemLabel
                    color: root.tileInk
                    font.family: ctrl.effectiveAppFont
                    font.pixelSize: 10
                    font.weight: Font.Medium
                }
            }
        }

        // 拖动底部红色移除区
        Rectangle {
            visible: root.dragSourceIndex >= 0
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 26
            radius: 8
            z: 15
            color: root.overRemoveZone ? "#D9DC2626" : root.dangerBg
            border.width: 1
            border.color: root.dangerInk

            Row {
                anchors.centerIn: parent
                spacing: 5

                Rin.IconWidget {
                    anchors.verticalCenter: parent.verticalCenter
                    icon: "ic_fluent_delete_20_regular"
                    size: 13
                    color: root.overRemoveZone ? "#FFFFFF" : root.dangerInk
                }

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.t("launcher.dragToRemove", "Drop here to remove")
                    color: root.overRemoveZone ? "#FFFFFF" : root.dangerInk
                    font.family: ctrl.effectiveAppFont
                    font.pixelSize: 10
                    font.weight: Font.Medium
                }
            }
        }

        // 外部拖入桌面图标时的高亮提示遮罩
        Rectangle {
            visible: externalDropArea.containsDrag
            anchors.fill: parent
            radius: 12
            z: 25
            color: root.accentSoft
            border.width: 2
            border.color: root.accent

            Column {
                anchors.centerIn: parent
                spacing: 4

                Rin.IconWidget {
                    anchors.horizontalCenter: parent.horizontalCenter
                    icon: "ic_fluent_arrow_download_20_regular"
                    size: 22
                    color: root.accent
                }

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: root.t("launcher.dropToPin", "Release to pin to launcher")
                    color: root.accent
                    font.family: ctrl.effectiveAppFont
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                }
            }
        }
    }
}
