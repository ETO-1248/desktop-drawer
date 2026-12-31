import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import RinUI

Window {
    id: win
    objectName: "settingsWindow"

    width: 860
    height: 900
    visible: false
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.Tool | Qt.NoDropShadowWindowHint
    title: ctrl.strings["settings.title"] || "DeskDrawer"
    titleBarHeight: 0
    titleEnabled: false
    minimizeVisible: false
    maximizeVisible: false
    closeVisible: false

    property string initialCardId: ""
    property string activeTab: "drawers"
    property string expandedId: "clock"
    property string toastText: ""
    property bool confirmVisible: false

    UiTheme {
        id: ui
        dark: ctrl.darkTheme
    }

    function refreshRows() {
        drawerModel.clear()
        const cards = ctrl.cards
        for (let i = 0; i < cards.length; ++i) {
            const card = cards[i]
            drawerModel.append({
                "cardId": card.id,
                "autoCollapse": card.autoCollapse,
                "collapseDelay": card.collapseDelay,
                "allowSwipe": card.allowSwipe,
                "swipeThreshold": card.swipeThreshold,
                "touchDeadzone": card.touchDeadzone,
                "folded": card.folded,
                "hidden": card.hidden
            })
        }
    }

    function showToast(message) {
        win.toastText = message
        toast.shown = true
        toastTimer.restart()
    }

    function saveSettings() {
        if (ctrl.commitSave())
            showToast(ctrl.strings["settings.saved"] || "Saved")
        else
            showToast(ctrl.strings["settings.saveFailed"] || "Save failed")
    }

    function requestClose() {
        if (ctrl.dirty)
            win.confirmVisible = true
        else
            win.visible = false
    }

    function discardAndClose() {
        ctrl.revertToSaved()
        refreshRows()
        win.confirmVisible = false
        win.visible = false
    }

    function saveAndClose() {
        if (ctrl.commitSave()) {
            win.confirmVisible = false
            win.visible = false
        } else {
            showToast(ctrl.strings["settings.saveFailed"] || "Save failed")
        }
    }

    onVisibleChanged: {
        if (visible) {
            confirmVisible = false
            refreshRows()
            expandedId = initialCardId !== "" ? initialCardId : "clock"
        }
    }

    onClosing: (close) => {
        if (ctrl.dirty) {
            close.accepted = false
            confirmVisible = true
        }
    }

    Shortcut {
        sequence: "Ctrl+S"
        onActivated: win.saveSettings()
    }

    ListModel {
        id: drawerModel
    }

    // ---------- 外层双层柔阴影（留 6px 透明边防裁剪） ----------
    Rectangle {
        anchors.fill: panel
        anchors.margins: -3
        anchors.topMargin: 2
        anchors.bottomMargin: -5
        radius: panel.radius + 3
        color: ui.shadowAmbient
    }

    Rectangle {
        anchors.fill: panel
        anchors.topMargin: 2
        anchors.bottomMargin: -2
        radius: panel.radius + 1
        color: ui.shadowColor
    }

    // ---------- 主圆角面板 ----------
    Rectangle {
        id: panel
        anchors.fill: parent
        anchors.margins: 6
        radius: 22
        color: ui.panelBg
        border.color: ui.panelBorder
        border.width: 1

        Rectangle {
            anchors.fill: parent
            anchors.margins: 1
            radius: Math.max(0, panel.radius - 1)
            color: "transparent"
            border.width: 1
            border.color: ui.cardInnerHighlight
        }
    }

    Item {
        id: layoutRoot
        anchors.fill: panel
        anchors.margins: 20

        // ---------- 顶栏（支持空白处拖动无边框窗口） ----------
        Item {
            id: header
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            height: 54

            MouseArea {
                anchors.fill: parent
                onPressed: win.startSystemMove()
            }

            Row {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                spacing: 12

                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 36
                    height: 36
                    radius: 10
                    color: ui.accent

                    Text {
                        anchors.centerIn: parent
                        text: "D"
                        color: "#FFFFFF"
                        font.pixelSize: 18
                        font.bold: true
                    }
                }

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 2

                    Text {
                        text: ctrl.strings["settings.title"] || "DeskDrawer"
                        color: ui.ink
                        font.pixelSize: 16
                        font.bold: true
                    }
                    Text {
                        text: ctrl.strings["settings.subtitle"] || ""
                        color: ui.inkMuted
                        font.pixelSize: 11
                    }
                }
            }

            Row {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 8

                Rectangle {
                    visible: ctrl.dirty
                    anchors.verticalCenter: parent.verticalCenter
                    height: 24
                    width: dirtyRow.implicitWidth + 18
                    radius: 12
                    color: ui.warnBg
                    border.width: 1
                    border.color: ui.warnBorder

                    Row {
                        id: dirtyRow
                        anchors.centerIn: parent
                        spacing: 6

                        Rectangle {
                            anchors.verticalCenter: parent.verticalCenter
                            width: 6
                            height: 6
                            radius: 3
                            color: ui.warnInk
                        }

                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: ctrl.strings["settings.unsaved"] || ""
                            color: ui.warnInk
                            font.pixelSize: 11
                            font.weight: Font.Medium
                        }
                    }
                }

                Button {
                    text: ctrl.strings["settings.save"] || "Save"
                    highlighted: true
                    onClicked: win.saveSettings()
                }
                Button {
                    text: ctrl.strings["settings.close"] || "Close"
                    flat: true
                    onClicked: win.requestClose()
                }
            }
        }

        Rectangle {
            id: headerLine
            anchors.top: header.bottom
            anchors.topMargin: 4
            anchors.left: parent.left
            anchors.right: parent.right
            height: 1
            color: ui.divider
        }

        Row {
            anchors.top: headerLine.bottom
            anchors.topMargin: 14
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            spacing: 16

            // ---------- 左侧导航栏 ----------
            Rectangle {
                id: nav
                width: 188
                height: parent.height
                radius: 16
                color: ui.surfaceSubtle
                border.color: ui.cardBorder
                border.width: 1

                Column {
                    anchors.top: parent.top
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.margins: 10
                    spacing: 6

                    Item {
                        width: parent.width
                        height: navBtnDrawers.implicitHeight

                        Rectangle {
                            visible: win.activeTab === "drawers"
                            anchors.left: parent.left
                            anchors.verticalCenter: parent.verticalCenter
                            width: 3
                            height: 18
                            radius: 2
                            color: ui.accent
                            z: 2
                        }

                        Button {
                            id: navBtnDrawers
                            width: parent.width
                            text: ctrl.strings["settings.tab.drawers"] || ""
                            highlighted: win.activeTab === "drawers"
                            onClicked: win.activeTab = "drawers"
                        }
                    }

                    Item {
                        width: parent.width
                        height: navBtnGeneral.implicitHeight

                        Rectangle {
                            visible: win.activeTab === "general"
                            anchors.left: parent.left
                            anchors.verticalCenter: parent.verticalCenter
                            width: 3
                            height: 18
                            radius: 2
                            color: ui.accent
                            z: 2
                        }

                        Button {
                            id: navBtnGeneral
                            width: parent.width
                            text: ctrl.strings["settings.tab.general"] || ""
                            highlighted: win.activeTab === "general"
                            onClicked: win.activeTab = "general"
                        }
                    }
                }

                // 底部持久化提示卡片
                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.margins: 10
                    height: navNoteText.implicitHeight + 20
                    radius: 11
                    color: ui.surfaceInset
                    border.width: 1
                    border.color: ui.divider

                    Text {
                        id: navNoteText
                        anchors.fill: parent
                        anchors.margins: 10
                        text: ctrl.strings["settings.general.note"] || ""
                        color: ui.inkMuted
                        font.pixelSize: 10
                        wrapMode: Text.Wrap
                        lineHeight: 1.35
                    }
                }
            }

            // ---------- 右侧主内容区 ----------
            Item {
                id: contentArea
                width: parent.width - nav.width - 16
                height: parent.height

                // ===== Tab 1：逐抽屉独立行为 =====
                Item {
                    id: drawersPage
                    anchors.fill: parent
                    visible: win.activeTab === "drawers"

                    Flickable {
                        id: drawerFlick
                        anchors.fill: parent
                        clip: true
                        contentWidth: width
                        contentHeight: drawerColumn.height + 12
                        boundsBehavior: Flickable.StopAtBounds

                        Column {
                            id: drawerColumn
                            width: drawerFlick.width
                            spacing: 10

                            Rectangle {
                                width: parent.width
                                height: drawersDescText.implicitHeight + 20
                                radius: 12
                                color: ui.surfaceSubtle
                                border.width: 1
                                border.color: ui.divider

                                Text {
                                    id: drawersDescText
                                    anchors.fill: parent
                                    anchors.margins: 10
                                    text: ctrl.strings["settings.drawers.desc"] || ""
                                    color: ui.inkMuted
                                    font.pixelSize: 12
                                    wrapMode: Text.Wrap
                                    lineHeight: 1.35
                                }
                            }

                            Repeater {
                                model: drawerModel

                                delegate: Rectangle {
                                    id: rowCard
                                    readonly property bool isExpanded: win.expandedId === cardId

                                    width: drawerColumn.width
                                    height: isExpanded ? 54 + bodyColumn.height + 30 : 54
                                    radius: 15
                                    clip: true
                                    color: ui.cardBg
                                    border.width: 1
                                    border.color: isExpanded
                                        ? ui.accent
                                        : (rowHeaderMouse.containsMouse ? ui.accentBorder : ui.cardBorder)

                                    Behavior on height { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                                    Behavior on border.color { ColorAnimation { duration: 140 } }

                                    Item {
                                        id: rowHeader
                                        height: 54
                                        width: parent.width

                                        MouseArea {
                                            id: rowHeaderMouse
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: win.expandedId = (win.expandedId === cardId ? "" : cardId)
                                        }

                                        Row {
                                            anchors.left: parent.left
                                            anchors.leftMargin: 14
                                            anchors.verticalCenter: parent.verticalCenter
                                            spacing: 8

                                            Text {
                                                anchors.verticalCenter: parent.verticalCenter
                                                text: rowCard.isExpanded ? "▾" : "▸"
                                                color: rowCard.isExpanded ? ui.accent : ui.inkSoft
                                                font.pixelSize: 12
                                            }

                                            Rectangle {
                                                anchors.verticalCenter: parent.verticalCenter
                                                width: 26
                                                height: 20
                                                radius: 6
                                                color: ui.surfaceInset

                                                Text {
                                                    anchors.centerIn: parent
                                                    text: "#" + (index + 1)
                                                    color: ui.inkMuted
                                                    font.pixelSize: 10
                                                    font.family: "Consolas"
                                                    font.weight: Font.DemiBold
                                                }
                                            }

                                            Text {
                                                anchors.verticalCenter: parent.verticalCenter
                                                text: ctrl.strings["module." + cardId] || cardId
                                                color: ui.ink
                                                font.pixelSize: 13
                                                font.bold: true
                                            }

                                            Text {
                                                anchors.verticalCenter: parent.verticalCenter
                                                text: cardId + "/"
                                                color: ui.inkSoft
                                                font.pixelSize: 11
                                                font.family: "Consolas"
                                            }

                                            Rectangle {
                                                visible: autoCollapse
                                                anchors.verticalCenter: parent.verticalCenter
                                                height: 20
                                                width: autoLabel.implicitWidth + 14
                                                radius: 10
                                                color: ui.accentSoft

                                                Text {
                                                    id: autoLabel
                                                    anchors.centerIn: parent
                                                    text: ctrl.strings["drawer.autoBadge"] || ""
                                                    color: ui.accent
                                                    font.pixelSize: 10
                                                    font.weight: Font.Medium
                                                }
                                            }
                                        }

                                        Row {
                                            anchors.right: parent.right
                                            anchors.rightMargin: 12
                                            anchors.verticalCenter: parent.verticalCenter
                                            spacing: 6

                                            Button {
                                                text: folded
                                                    ? (ctrl.strings["drawer.unfold"] || "")
                                                    : (ctrl.strings["drawer.fold"] || "")
                                                flat: true
                                                onClicked: {
                                                    const next = !folded
                                                    drawerModel.setProperty(index, "folded", next)
                                                    ctrl.setFolded(cardId, next)
                                                }
                                            }
                                            Button {
                                                text: hidden
                                                    ? (ctrl.strings["drawer.show"] || "")
                                                    : (ctrl.strings["drawer.hide"] || "")
                                                flat: true
                                                onClicked: {
                                                    const next = !hidden
                                                    drawerModel.setProperty(index, "hidden", next)
                                                    ctrl.setHidden(cardId, next)
                                                }
                                            }
                                        }
                                    }

                                    // 展开态内嵌行为配置卡片
                                    Rectangle {
                                        id: rowBody
                                        visible: opacity > 0.01
                                        opacity: rowCard.isExpanded ? 1.0 : 0.0
                                        enabled: rowCard.isExpanded
                                        anchors.top: rowHeader.bottom
                                        x: 12
                                        width: parent.width - 24
                                        height: bodyColumn.height + 16
                                        radius: 12
                                        color: ui.surfaceInset
                                        border.width: 1
                                        border.color: ui.divider

                                        Behavior on opacity { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }

                                        Column {
                                            id: bodyColumn
                                            x: 14
                                            y: 8
                                            width: parent.width - 28
                                            spacing: 4

                                            Item {
                                                width: parent.width
                                                height: 36
                                                Text {
                                                    anchors.left: parent.left
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    text: ctrl.strings["settings.drawers.autoCollapse"] || ""
                                                    color: ui.ink
                                                    font.pixelSize: 12
                                                }
                                                Switch {
                                                    anchors.right: parent.right
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    checked: autoCollapse
                                                    onToggled: {
                                                        drawerModel.setProperty(index, "autoCollapse", checked)
                                                        ctrl.setBehavior(cardId, "autoCollapse", checked)
                                                    }
                                                }
                                            }

                                            Rectangle { width: parent.width; height: 1; color: ui.divider }

                                            Item {
                                                width: parent.width
                                                height: 36
                                                Text {
                                                    id: delayTitle
                                                    anchors.left: parent.left
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    text: ctrl.strings["settings.drawers.delay"] || ""
                                                    color: ui.ink
                                                    font.pixelSize: 12
                                                }
                                                Slider {
                                                    anchors.left: delayTitle.right
                                                    anchors.leftMargin: 18
                                                    anchors.right: delayPill.left
                                                    anchors.rightMargin: 10
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    from: 200
                                                    to: 3000
                                                    stepSize: 100
                                                    value: collapseDelay
                                                    onMoved: {
                                                        drawerModel.setProperty(index, "collapseDelay", value)
                                                        ctrl.setBehavior(cardId, "collapseDelay", value)
                                                    }
                                                }
                                                Rectangle {
                                                    id: delayPill
                                                    anchors.right: parent.right
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: 66
                                                    height: 22
                                                    radius: 6
                                                    color: ui.surfaceSolid
                                                    border.width: 1
                                                    border.color: ui.divider

                                                    Text {
                                                        anchors.centerIn: parent
                                                        text: collapseDelay + " ms"
                                                        color: ui.inkMuted
                                                        font.pixelSize: 11
                                                        font.family: "Consolas"
                                                    }
                                                }
                                            }

                                            Rectangle { width: parent.width; height: 1; color: ui.divider }

                                            Item {
                                                width: parent.width
                                                height: 36
                                                Text {
                                                    anchors.left: parent.left
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    text: ctrl.strings["settings.drawers.allowSwipe"] || ""
                                                    color: ui.ink
                                                    font.pixelSize: 12
                                                }
                                                Switch {
                                                    anchors.right: parent.right
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    checked: allowSwipe
                                                    onToggled: {
                                                        drawerModel.setProperty(index, "allowSwipe", checked)
                                                        ctrl.setBehavior(cardId, "allowSwipe", checked)
                                                    }
                                                }
                                            }

                                            Rectangle { width: parent.width; height: 1; color: ui.divider }

                                            Item {
                                                width: parent.width
                                                height: 36
                                                Text {
                                                    id: thresholdTitle
                                                    anchors.left: parent.left
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    text: ctrl.strings["settings.drawers.threshold"] || ""
                                                    color: ui.ink
                                                    font.pixelSize: 12
                                                }
                                                Slider {
                                                    anchors.left: thresholdTitle.right
                                                    anchors.leftMargin: 18
                                                    anchors.right: thresholdPill.left
                                                    anchors.rightMargin: 10
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    from: 8
                                                    to: 200
                                                    stepSize: 4
                                                    value: swipeThreshold
                                                    onMoved: {
                                                        drawerModel.setProperty(index, "swipeThreshold", value)
                                                        ctrl.setBehavior(cardId, "swipeThreshold", value)
                                                    }
                                                }
                                                Rectangle {
                                                    id: thresholdPill
                                                    anchors.right: parent.right
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: 66
                                                    height: 22
                                                    radius: 6
                                                    color: ui.surfaceSolid
                                                    border.width: 1
                                                    border.color: ui.divider

                                                    Text {
                                                        anchors.centerIn: parent
                                                        text: swipeThreshold + " px"
                                                        color: ui.inkMuted
                                                        font.pixelSize: 11
                                                        font.family: "Consolas"
                                                    }
                                                }
                                            }

                                            Rectangle { width: parent.width; height: 1; color: ui.divider }

                                            Item {
                                                width: parent.width
                                                height: 36
                                                Text {
                                                    id: deadzoneTitle
                                                    anchors.left: parent.left
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    text: ctrl.strings["settings.drawers.deadzone"] || ""
                                                    color: ui.ink
                                                    font.pixelSize: 12
                                                }
                                                Slider {
                                                    anchors.left: deadzoneTitle.right
                                                    anchors.leftMargin: 18
                                                    anchors.right: deadzonePill.left
                                                    anchors.rightMargin: 10
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    from: 0
                                                    to: 64
                                                    stepSize: 4
                                                    value: touchDeadzone
                                                    onMoved: {
                                                        drawerModel.setProperty(index, "touchDeadzone", value)
                                                        ctrl.setBehavior(cardId, "touchDeadzone", value)
                                                    }
                                                }
                                                Rectangle {
                                                    id: deadzonePill
                                                    anchors.right: parent.right
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: 66
                                                    height: 22
                                                    radius: 6
                                                    color: ui.surfaceSolid
                                                    border.width: 1
                                                    border.color: ui.divider

                                                    Text {
                                                        anchors.centerIn: parent
                                                        text: touchDeadzone + " px"
                                                        color: ui.inkMuted
                                                        font.pixelSize: 11
                                                        font.family: "Consolas"
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // ===== Tab 2：全局设置 =====
                Item {
                    id: generalPage
                    anchors.fill: parent
                    visible: win.activeTab === "general"

                    Column {
                        width: parent.width
                        spacing: 12

                        Rectangle {
                            width: parent.width
                            height: generalColumn.height + 32
                            radius: 16
                            color: ui.cardBg
                            border.color: ui.cardBorder
                            border.width: 1

                            Column {
                                id: generalColumn
                                x: 18
                                y: 16
                                width: parent.width - 36
                                spacing: 8

                                Text {
                                    text: ctrl.strings["settings.general.appearance"] || ""
                                    color: ui.ink
                                    font.pixelSize: 14
                                    font.bold: true
                                    bottomPadding: 4
                                }

                                Item {
                                    width: parent.width
                                    height: 44

                                    Text {
                                        anchors.left: parent.left
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: ctrl.strings["settings.general.language"] || ""
                                        color: ui.ink
                                        font.pixelSize: 13
                                    }
                                    ComboBox {
                                        anchors.right: parent.right
                                        anchors.verticalCenter: parent.verticalCenter
                                        width: 240
                                        height: 34
                                        model: [
                                            ctrl.strings["settings.language.auto"] || "",
                                            ctrl.strings["settings.language.zh_CN"] || "",
                                            ctrl.strings["settings.language.en_US"] || ""
                                        ]
                                        currentIndex: ["auto", "zh_CN", "en_US"].indexOf(ctrl.language)
                                        onActivated: (index) => ctrl.setLanguage(["auto", "zh_CN", "en_US"][index])
                                    }
                                }

                                Rectangle { width: parent.width; height: 1; color: ui.divider }

                                Item {
                                    width: parent.width
                                    height: 44

                                    Text {
                                        anchors.left: parent.left
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: ctrl.strings["settings.general.theme"] || ""
                                        color: ui.ink
                                        font.pixelSize: 13
                                    }
                                    ComboBox {
                                        anchors.right: parent.right
                                        anchors.verticalCenter: parent.verticalCenter
                                        width: 240
                                        height: 34
                                        model: [
                                            ctrl.strings["settings.theme.auto"] || "",
                                            ctrl.strings["settings.theme.light"] || "",
                                            ctrl.strings["settings.theme.dark"] || ""
                                        ]
                                        currentIndex: ["auto", "light", "dark"].indexOf(ctrl.theme)
                                        onActivated: (index) => ctrl.setTheme(["auto", "light", "dark"][index])
                                    }
                                }

                                Rectangle { width: parent.width; height: 1; color: ui.divider }

                                Item {
                                    width: parent.width
                                    height: 44

                                    Text {
                                        anchors.left: parent.left
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: ctrl.strings["settings.general.dock"] || ""
                                        color: ui.ink
                                        font.pixelSize: 13
                                    }
                                    ComboBox {
                                        anchors.right: parent.right
                                        anchors.verticalCenter: parent.verticalCenter
                                        width: 240
                                        height: 34
                                        model: [
                                            ctrl.strings["dock.top"] || "",
                                            ctrl.strings["dock.bottom"] || ""
                                        ]
                                        currentIndex: ctrl.dockAnchor === "top" ? 0 : 1
                                        onActivated: (index) => ctrl.setDockAnchor(index === 0 ? "top" : "bottom")
                                    }
                                }
                            }
                        }

                        Rectangle {
                            width: parent.width
                            height: generalNoteText.implicitHeight + 20
                            radius: 12
                            color: ui.surfaceSubtle
                            border.width: 1
                            border.color: ui.divider

                            Text {
                                id: generalNoteText
                                anchors.fill: parent
                                anchors.margins: 10
                                text: ctrl.strings["settings.general.note"] || ""
                                color: ui.inkMuted
                                font.pixelSize: 11
                                wrapMode: Text.Wrap
                                lineHeight: 1.35
                            }
                        }
                    }
                }
            }
        }
    }

    // ---------- 底部轻量提示胶囊 ----------
    Rectangle {
        id: toast
        property bool shown: false

        visible: opacity > 0.01
        opacity: shown ? 1.0 : 0.0
        z: 100
        anchors.horizontalCenter: panel.horizontalCenter
        anchors.bottom: panel.bottom
        anchors.bottomMargin: 22
        height: 36
        width: toastRow.implicitWidth + 28
        radius: 18
        color: ui.surfaceSolid
        border.color: ui.panelBorder
        border.width: 1

        Behavior on opacity { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }

        Row {
            id: toastRow
            anchors.centerIn: parent
            spacing: 8

            Rectangle {
                anchors.verticalCenter: parent.verticalCenter
                width: 7
                height: 7
                radius: 4
                color: ui.accent
            }

            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: win.toastText
                color: ui.ink
                font.pixelSize: 12
                font.weight: Font.Medium
            }
        }
    }

    Timer {
        id: toastTimer
        interval: 1800
        repeat: false
        onTriggered: toast.shown = false
    }

    // ---------- 未保存关闭确认弹窗 ----------
    Rectangle {
        id: confirmOverlay
        visible: win.confirmVisible
        z: 200
        anchors.fill: panel
        radius: panel.radius
        color: ui.overlay

        // 吸收背景点击，防止穿透到下层控件
        MouseArea {
            anchors.fill: parent
        }

        Rectangle {
            anchors.centerIn: confirmBox
            anchors.verticalCenterOffset: 4
            width: confirmBox.width + 4
            height: confirmBox.height + 4
            radius: confirmBox.radius + 2
            color: ui.shadowColor
        }

        Rectangle {
            id: confirmBox
            width: 400
            height: confirmColumn.implicitHeight + 44
            radius: 20
            color: ui.panelBg
            border.color: ui.panelBorder
            border.width: 1
            anchors.centerIn: parent

            Column {
                id: confirmColumn
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                anchors.margins: 24
                spacing: 12

                Text {
                    text: ctrl.strings["settings.unsaved.title"] || ""
                    color: ui.ink
                    font.pixelSize: 16
                    font.bold: true
                }
                Text {
                    width: parent.width
                    text: ctrl.strings["settings.unsaved.desc"] || ""
                    color: ui.inkMuted
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                    lineHeight: 1.4
                }
                Item { width: 1; height: 4 }
                Item {
                    width: parent.width
                    height: 36

                    Row {
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 8

                        Button {
                            text: ctrl.strings["settings.unsaved.cancel"] || ""
                            flat: true
                            onClicked: win.confirmVisible = false
                        }
                        Button {
                            text: ctrl.strings["settings.unsaved.discard"] || ""
                            onClicked: win.discardAndClose()
                        }
                        Button {
                            text: ctrl.strings["settings.unsaved.saveClose"] || ""
                            highlighted: true
                            onClicked: win.saveAndClose()
                        }
                    }
                }
            }
        }
    }
}
