import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import RinUI
import DeskDrawerUI

// 官方启动器模块总控设置片段（单/双击切换 + 启动器布局交互画布 + 图标修改与重命名）
Column {
    id: root

    property var bridge: null
    spacing: 4

    // 显式适配深浅主题，避免未定义颜色回退为纯白导致深色模式下白字撞背景
    readonly property bool isDark: (typeof ctrl !== "undefined" && ctrl) ? ctrl.darkTheme : false
    readonly property color previewCardBg: isDark ? "#232730" : "#F3F6FA"
    readonly property color previewCardBorder: isDark ? "#3A4252" : "#D6DFEA"
    readonly property color previewTileBg: isDark ? "#2E3440" : "#FFFFFF"
    readonly property color previewTileBgHover: isDark ? "#3A4252" : "#EBF1F8"
    readonly property color previewTileBorder: isDark ? "#454F63" : "#D8E0EA"
    readonly property color previewTileText: isDark ? "#F1F5F9" : "#0F172A"
    readonly property color previewDropBg: isDark ? "#E6232730" : "#E6F3F6FA"

    // 布局画布拖拽状态（支持按住即拖、跨行跨图标排序、锁定外层页面滚动）
    property int dragSourceIndex: -1
    property string dragItemId: ""
    property string dragItemLabel: ""
    property string dragItemIconUrl: ""
    property string dragItemFallbackIcon: "ic_fluent_apps_20_regular"
    property real dragGhostX: 0
    property real dragGhostY: 0
    property bool overRemoveZone: false
    property int hoverTargetIndex: -1

    // 拖拽期间临时锁定祖先 Flickable，防止上下移动图标时误触发页面滚动
    property var lockedFlickables: []

    // 当前正在编辑弹窗中修改的磁贴下标
    property int editIndex: -1

    Component.onDestruction: unlockAncestorFlickables()

    function t(key, fallback) {
        if (root.bridge && root.bridge.strings && root.bridge.strings[key] !== undefined)
            return root.bridge.strings[key]
        return fallback
    }

    function lockAncestorFlickables() {
        unlockAncestorFlickables()
        var saved = []
        var cur = root.parent
        while (cur) {
            if (cur.hasOwnProperty("contentY") && cur.hasOwnProperty("interactive")) {
                saved.push({ item: cur, prev: cur.interactive })
                cur.interactive = false
            }
            cur = cur.parent
        }
        lockedFlickables = saved
    }

    function unlockAncestorFlickables() {
        for (var i = 0; i < lockedFlickables.length; ++i) {
            var rec = lockedFlickables[i]
            if (rec && rec.item) {
                try {
                    rec.item.interactive = rec.prev
                } catch (e) {}
            }
        }
        lockedFlickables = []
    }

    function openEditDialog(idx) {
        if (!root.bridge)
            return
        var items = root.bridge.tiles
        if (idx < 0 || idx >= items.length)
            return
        editIndex = idx
        var item = items[idx]
        editDialogLoader.active = true
        if (editDialogLoader.item)
            editDialogLoader.item.openForItem(item.label, item.target)
    }

    function currentEditItem() {
        if (!root.bridge || editIndex < 0)
            return null
        var items = root.bridge.tiles
        return (editIndex < items.length) ? items[editIndex] : null
    }

    function beginSimDrag(idx, data, tileObj, mouseX, mouseY) {
        lockAncestorFlickables()
        var pt = tileObj.mapToItem(simCanvas, mouseX, mouseY)
        dragSourceIndex = idx
        dragItemId = data.id
        dragItemLabel = data.label
        dragItemIconUrl = data.iconUrl
        dragItemFallbackIcon = data.fallbackIcon
        dragGhostX = pt.x - tileObj.width / 2
        dragGhostY = pt.y - tileObj.height / 2
        updateSimDragTarget(pt.x, pt.y)
    }

    function updateSimDragTarget(px, py) {
        // 拖到底部红色移除条或拖出布局卡片外围即判定为移除
        if (py > drawerPreviewCard.y + drawerPreviewCard.height + 2
            || px < drawerPreviewCard.x - 18
            || px > drawerPreviewCard.x + drawerPreviewCard.width + 18
            || py < drawerPreviewCard.y - 18) {
            overRemoveZone = true
            hoverTargetIndex = -1
            return
        }
        overRemoveZone = false
        var total = root.bridge ? root.bridge.itemCount : 0
        if (total <= 0) {
            hoverTargetIndex = -1
            return
        }
        // 使用 mapToItem 直接映射到居中后的 simGrid 局部坐标系，确保跨行跨图标精准命中
        var gridPt = simCanvas.mapToItem(simGrid, px, py)
        var cols = root.bridge ? root.bridge.columns : 4
        var stride = simCanvas.tileSize + simCanvas.gap
        if (stride <= 0) {
            hoverTargetIndex = -1
            return
        }
        var c = Math.max(0, Math.min(cols - 1, Math.floor((gridPt.x + simCanvas.gap * 0.5) / stride)))
        var r = Math.max(0, Math.floor((gridPt.y + simCanvas.gap * 0.5) / stride))
        hoverTargetIndex = Math.max(0, Math.min(total - 1, r * cols + c))
    }

    function finishSimDrag() {
        var srcIdx = dragSourceIndex
        var srcId = dragItemId
        var rm = overRemoveZone
        var dstIdx = hoverTargetIndex
        dragSourceIndex = -1
        dragItemId = ""
        overRemoveZone = false
        hoverTargetIndex = -1
        unlockAncestorFlickables()
        if (!root.bridge || srcIdx < 0)
            return
        if (rm && srcId !== "") {
            root.bridge.removeById(srcId, false)
        } else if (dstIdx >= 0 && dstIdx !== srcIdx) {
            root.bridge.moveItemTo(srcIdx, dstIdx, false)
        }
    }

    function cancelSimDrag() {
        dragSourceIndex = -1
        dragItemId = ""
        overRemoveZone = false
        hoverTargetIndex = -1
        unlockAncestorFlickables()
    }

    Text {
        typography: Typography.BodyStrong
        text: root.t("launcher.settings.section", "Launcher behavior")
        bottomPadding: 4
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_cursor_click_20_regular"
        title: root.t("launcher.settings.openTrigger", "Open trigger")
        description: root.t("launcher.settings.openTriggerDesc", "")

        ScrollComboBox {
            Layout.preferredWidth: 160
            model: [
                root.t("launcher.settings.trigger.single", "Single click"),
                root.t("launcher.settings.trigger.double", "Double click")
            ]
            currentIndex: (root.bridge && root.bridge.openTrigger === "double") ? 1 : 0
            onActivated: (idx) => {
                if (root.bridge)
                    root.bridge.setOpenTrigger(idx === 1 ? "double" : "single")
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_apps_20_regular"
        title: root.t("launcher.settings.columns", "Tiles per row")

        Slider {
            id: columnsSlider
            Layout.preferredWidth: 160
            from: 2
            to: 5
            stepSize: 1
            snapMode: Slider.SnapOnRelease
            Component.onCompleted: value = root.bridge ? root.bridge.columns : 4

            Connections {
                target: root
                function onBridgeChanged() {
                    if (!columnsSlider.pressed && root.bridge)
                        columnsSlider.value = root.bridge.columns
                }
            }
            Connections {
                target: root.bridge
                ignoreUnknownSignals: true
                function onConfigChanged() {
                    if (!columnsSlider.pressed && root.bridge)
                        columnsSlider.value = root.bridge.columns
                }
            }

            onMoved: {
                if (!pressed && root.bridge)
                    root.bridge.setColumns(Math.round(value))
            }
            onPressedChanged: {
                if (!pressed && root.bridge)
                    root.bridge.setColumns(Math.round(value))
            }
        }
        Text {
            Layout.preferredWidth: 52
            horizontalAlignment: Text.AlignRight
            typography: Typography.Caption
            color: Theme.currentTheme.colors.textSecondaryColor
            text: Math.round(columnsSlider.value) + root.t("launcher.settings.colUnit", "")
        }
    }

    // 启动器布局交互画布（支持桌面拖入、按住即拖跨图标排序/移除、单击图标编辑重命名与更换图标）
    Item { width: 1; height: 8 }

    RowLayout {
        width: parent.width
        spacing: 8

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2

            Text {
                typography: Typography.BodyStrong
                text: root.t("launcher.settings.simulatorTitle", "Launcher layout")
            }

            Text {
                typography: Typography.Caption
                color: Theme.currentTheme.colors.textSecondaryColor
                wrapMode: Text.Wrap
                Layout.fillWidth: true
                text: root.t("launcher.settings.simulatorDesc", "Drag desktop files here to pin, hold and drag tiles across icons to reorder or remove, click a tile to rename or change icon.")
            }
        }

        Button {
            icon.name: "ic_fluent_folder_open_20_regular"
            text: root.t("launcher.settings.pickFile", "Add file")
            onClicked: if (root.bridge) root.bridge.addFileFromDialog()
        }
    }

    Item { width: 1; height: 4 }

    Frame {
        id: simFrame
        width: parent.width
        hoverable: false
        padding: 16

        Item {
            id: simCanvas
            width: parent.width
            readonly property int cols: root.bridge ? root.bridge.columns : 4
            readonly property int gap: 10
            readonly property int tileSize: 72
            readonly property var tileList: root.bridge ? root.bridge.tiles : []
            readonly property int rows: Math.max(2, Math.ceil(tileList.length / Math.max(1, cols)))
            implicitHeight: Math.max(210, rows * tileSize + Math.max(0, rows - 1) * gap + 56)
            height: implicitHeight

            // 支持从 Windows 桌面/资源管理器直接拖入图标到启动器布局
            DropArea {
                id: simDropArea
                anchors.fill: parent
                onEntered: (drag) => {
                    if (drag.hasUrls)
                        drag.accept(Qt.CopyAction)
                    else
                        drag.accepted = false
                }
                onDropped: (drop) => {
                    if (drop.hasUrls && root.bridge) {
                        root.bridge.addDroppedUrls(drop.urls, false)
                        drop.acceptProposedAction()
                    }
                }
            }

            // 模拟右侧桌面抽屉外观的布局卡片
            Rectangle {
                id: drawerPreviewCard
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.top: parent.top
                width: Math.min(parent.width, simCanvas.cols * simCanvas.tileSize + (simCanvas.cols - 1) * simCanvas.gap + 28)
                height: parent.height - 36
                radius: 14
                color: root.previewCardBg
                border.width: simDropArea.containsDrag ? 2 : 1
                border.color: simDropArea.containsDrag
                    ? Theme.currentTheme.colors.primaryColor
                    : root.previewCardBorder

                Text {
                    visible: simCanvas.tileList.length === 0 && !simDropArea.containsDrag
                    anchors.centerIn: parent
                    width: parent.width - 24
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    typography: Typography.Caption
                    color: Theme.currentTheme.colors.textSecondaryColor
                    text: root.t("launcher.empty", "Drag desktop icons here to pin")
                }

                Grid {
                    id: simGrid
                    visible: simCanvas.tileList.length > 0
                    anchors.centerIn: parent
                    columns: simCanvas.cols
                    spacing: simCanvas.gap

                    Repeater {
                        model: simCanvas.tileList

                        delegate: Rectangle {
                            id: simTile
                            readonly property bool broken: !modelData.valid
                            readonly property bool isBeingDragged: root.dragSourceIndex === index
                            readonly property bool isDropTarget: root.dragSourceIndex >= 0 && root.hoverTargetIndex === index && !isBeingDragged

                            width: simCanvas.tileSize
                            height: simCanvas.tileSize
                            radius: 12
                            opacity: isBeingDragged ? 0.3 : 1.0
                            color: broken
                                ? Theme.currentTheme.colors.systemCriticalBackgroundColor
                                : (isDropTarget
                                    ? root.previewTileBgHover
                                    : (simTileMouse.containsMouse
                                        ? root.previewTileBgHover
                                        : root.previewTileBg))
                            border.width: isDropTarget ? 2 : 1
                            border.color: isDropTarget
                                ? Theme.currentTheme.colors.primaryColor
                                : (broken
                                    ? Theme.currentTheme.colors.systemCriticalColor
                                    : root.previewTileBorder)
                            scale: isDropTarget ? 1.04 : 1.0

                            Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

                            Column {
                                anchors.centerIn: parent
                                width: parent.width - 8
                                spacing: 4

                                Item {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    width: 30
                                    height: 30

                                    Image {
                                        anchors.fill: parent
                                        visible: modelData.iconUrl !== "" && status === Image.Ready
                                        source: modelData.iconUrl
                                        asynchronous: true
                                        sourceSize.width: 64
                                        sourceSize.height: 64
                                        fillMode: Image.PreserveAspectFit
                                        smooth: true
                                        mipmap: true
                                    }

                                    IconWidget {
                                        anchors.centerIn: parent
                                        visible: modelData.iconUrl === ""
                                        icon: modelData.fallbackIcon
                                        size: 22
                                        color: broken
                                            ? Theme.currentTheme.colors.systemCriticalColor
                                            : root.previewTileText
                                    }
                                }

                                Text {
                                    width: parent.width
                                    horizontalAlignment: Text.AlignHCenter
                                    elide: Text.ElideRight
                                    typography: Typography.Caption
                                    color: broken
                                        ? Theme.currentTheme.colors.systemCriticalColor
                                        : root.previewTileText
                                    text: modelData.label
                                }
                            }

                            MouseArea {
                                id: simTileMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                preventStealing: true
                                pressAndHoldInterval: 120
                                cursorShape: root.dragSourceIndex >= 0 ? Qt.ClosedHandCursor : Qt.PointingHandCursor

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
                                        root.beginSimDrag(index, modelData, simTile, mouse.x, mouse.y)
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
                                            root.beginSimDrag(index, modelData, simTile, mouse.x, mouse.y)
                                        }
                                    }
                                    if (root.dragSourceIndex === index) {
                                        var pt = simTile.mapToItem(simCanvas, mouse.x, mouse.y)
                                        root.dragGhostX = pt.x - simTile.width / 2
                                        root.dragGhostY = pt.y - simTile.height / 2
                                        root.updateSimDragTarget(pt.x, pt.y)
                                    }
                                }

                                onReleased: {
                                    if (root.dragSourceIndex === index)
                                        root.finishSimDrag()
                                }

                                onCanceled: {
                                    if (root.dragSourceIndex === index)
                                        root.cancelSimDrag()
                                }

                                onClicked: {
                                    if (blockNextClick) {
                                        blockNextClick = false
                                        return
                                    }
                                    if (root.dragSourceIndex < 0)
                                        root.openEditDialog(index)
                                }
                            }
                        }
                    }
                }

                // 外部文件拖入提示
                Rectangle {
                    visible: simDropArea.containsDrag
                    anchors.fill: parent
                    radius: 14
                    color: root.previewDropBg

                    Column {
                        anchors.centerIn: parent
                        spacing: 6

                        IconWidget {
                            anchors.horizontalCenter: parent.horizontalCenter
                            icon: "ic_fluent_arrow_download_20_regular"
                            size: 24
                            color: Theme.currentTheme.colors.primaryColor
                        }

                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            typography: Typography.BodyStrong
                            color: Theme.currentTheme.colors.primaryColor
                            text: root.t("launcher.dropToPin", "Release to pin to launcher")
                        }
                    }
                }
            }

            // 布局底部提示 / 拖出移除区
            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                height: 28
                radius: 8
                color: root.dragSourceIndex >= 0
                    ? (root.overRemoveZone
                        ? "#D9DC2626"
                        : Theme.currentTheme.colors.systemCriticalBackgroundColor)
                    : "transparent"
                border.width: root.dragSourceIndex >= 0 ? 1 : 0
                border.color: Theme.currentTheme.colors.systemCriticalColor

                Row {
                    anchors.centerIn: parent
                    spacing: 6

                    IconWidget {
                        visible: root.dragSourceIndex >= 0
                        anchors.verticalCenter: parent.verticalCenter
                        icon: "ic_fluent_delete_20_regular"
                        size: 14
                        color: root.overRemoveZone ? "#FFFFFF" : Theme.currentTheme.colors.systemCriticalColor
                    }

                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        typography: Typography.Caption
                        color: root.dragSourceIndex >= 0
                            ? (root.overRemoveZone ? "#FFFFFF" : Theme.currentTheme.colors.systemCriticalColor)
                            : Theme.currentTheme.colors.textSecondaryColor
                        text: root.dragSourceIndex >= 0
                            ? root.t("launcher.dragToRemove", "Drop here to remove")
                            : root.t("launcher.settings.simulatorHint", "Click any tile to rename or change icon · Hold & drag to reorder")
                    }
                }
            }

            // 拖动悬浮幽灵
            Rectangle {
                visible: root.dragSourceIndex >= 0
                x: root.dragGhostX
                y: root.dragGhostY
                width: simCanvas.tileSize
                height: simCanvas.tileSize
                radius: 12
                z: 20
                color: root.previewTileBgHover
                border.width: 2
                border.color: root.overRemoveZone
                    ? Theme.currentTheme.colors.systemCriticalColor
                    : Theme.currentTheme.colors.primaryColor
                opacity: 0.94
                scale: 1.05

                Column {
                    anchors.centerIn: parent
                    width: parent.width - 8
                    spacing: 4

                    Item {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 30
                        height: 30

                        Image {
                            anchors.fill: parent
                            visible: root.dragItemIconUrl !== ""
                            source: root.dragItemIconUrl
                            fillMode: Image.PreserveAspectFit
                        }

                        IconWidget {
                            anchors.centerIn: parent
                            visible: root.dragItemIconUrl === ""
                            icon: root.dragItemFallbackIcon
                            size: 22
                            color: root.previewTileText
                        }
                    }

                    Text {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        typography: Typography.Caption
                        color: root.previewTileText
                        text: root.dragItemLabel
                    }
                }
            }
        }
    }

    // 磁贴编辑弹窗（按需懒加载，关闭后自动销毁释放资源）
    Loader {
        id: editDialogLoader
        active: false
        sourceComponent: Dialog {
            id: editDialog
            parent: Overlay.overlay
            anchors.centerIn: parent
            modal: true
            title: root.t("launcher.settings.editTileTitle", "Edit Shortcut")

            function openForItem(labelText, targetText) {
                editLabelField.text = labelText || ""
                editTargetField.text = targetText || ""
                open()
            }

            onClosed: editDialogLoader.active = false

            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 380
                spacing: 12

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    Rectangle {
                        width: 52
                        height: 52
                        radius: 12
                        color: root.previewTileBg
                        border.width: 1
                        border.color: root.previewTileBorder

                        Image {
                            anchors.centerIn: parent
                            width: 36
                            height: 36
                            property var item: root.currentEditItem()
                            visible: item && item.iconUrl !== ""
                            source: item ? item.iconUrl : ""
                            asynchronous: true
                            sourceSize.width: 72
                            sourceSize.height: 72
                            fillMode: Image.PreserveAspectFit
                            smooth: true
                        }

                        IconWidget {
                            anchors.centerIn: parent
                            property var item: root.currentEditItem()
                            visible: !item || item.iconUrl === ""
                            icon: item ? item.fallbackIcon : "ic_fluent_apps_20_regular"
                            size: 24
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        RowLayout {
                            spacing: 8

                            Button {
                                icon.name: "ic_fluent_image_20_regular"
                                text: root.t("launcher.settings.changeIcon", "Change icon")
                                onClicked: {
                                    if (root.bridge && root.editIndex >= 0)
                                        root.bridge.pickCustomIcon(root.editIndex)
                                }
                            }

                            Button {
                                text: root.t("launcher.settings.resetIcon", "Restore original")
                                onClicked: {
                                    if (root.bridge && root.editIndex >= 0)
                                        root.bridge.resetCustomIcon(root.editIndex)
                                }
                            }
                        }

                        Text {
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            text: root.t("launcher.settings.iconSupportHint", "Supports PNG / JPG / ICO / SVG")
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        typography: Typography.BodyStrong
                        text: root.t("launcher.settings.renameLabel", "Name")
                    }

                    TextField {
                        id: editLabelField
                        Layout.fillWidth: true
                        placeholderText: root.t("launcher.settings.labelPlaceholder", "Label")
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        typography: Typography.BodyStrong
                        text: root.t("launcher.settings.targetLabel", "Target path / URL")
                    }

                    TextField {
                        id: editTargetField
                        Layout.fillWidth: true
                        placeholderText: root.t("launcher.settings.targetPlaceholder", "Path / URL / command")
                    }
                }
            }

            footer: DialogButtonBox {
                Button {
                    text: root.t("launcher.settings.deleteTile", "Remove")
                    DialogButtonBox.buttonRole: DialogButtonBox.DestructiveRole
                    onClicked: {
                        if (root.bridge && root.editIndex >= 0)
                            root.bridge.removeItem(root.editIndex)
                        root.editIndex = -1
                        editDialog.close()
                    }
                }

                Button {
                    text: root.t("launcher.settings.cancel", "Cancel")
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                    onClicked: {
                        root.editIndex = -1
                        editDialog.reject()
                    }
                }

                Button {
                    highlighted: true
                    text: root.t("launcher.settings.applyEdit", "Apply")
                    DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
                    onClicked: {
                        if (root.bridge && root.editIndex >= 0) {
                            root.bridge.renameItem(root.editIndex, editLabelField.text)
                            root.bridge.updateTarget(root.editIndex, editTargetField.text)
                        }
                        root.editIndex = -1
                        editDialog.accept()
                    }
                }
            }
        }
    }
}
