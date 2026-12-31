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
        toast.visible = true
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

    Rectangle {
        id: panel
        anchors.fill: parent
        radius: 24
        color: ui.panelBg
        border.color: ui.panelBorder
        border.width: 1
    }

    Item {
        id: layoutRoot
        anchors.fill: parent
        anchors.margins: 18

        Item {
            id: header
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            height: 52

            Column {
                anchors.left: parent.left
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

            Row {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 8

                Rectangle {
                    visible: ctrl.dirty
                    height: 22
                    width: dirtyLabel.implicitWidth + 16
                    radius: 11
                    color: ui.warnBg

                    Text {
                        id: dirtyLabel
                        anchors.centerIn: parent
                        text: ctrl.strings["settings.unsaved"] || ""
                        color: ui.warnInk
                        font.pixelSize: 11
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
            anchors.left: parent.left
            anchors.right: parent.right
            height: 1
            color: ui.cardBorder
        }

        Row {
            anchors.top: headerLine.bottom
            anchors.topMargin: 12
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            spacing: 14

            Rectangle {
                id: nav
                width: 176
                height: parent.height
                radius: 16
                color: ui.surfaceSubtle
                border.color: ui.cardBorder
                border.width: 1

                Column {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 6

                    Button {
                        width: parent.width
                        text: ctrl.strings["settings.tab.drawers"] || ""
                        highlighted: win.activeTab === "drawers"
                        onClicked: win.activeTab = "drawers"
                    }
                    Button {
                        width: parent.width
                        text: ctrl.strings["settings.tab.general"] || ""
                        highlighted: win.activeTab === "general"
                        onClicked: win.activeTab = "general"
                    }
                    Item { width: 1; height: 8 }
                    Text {
                        width: parent.width
                        text: ctrl.strings["settings.general.note"] || ""
                        color: ui.inkSoft
                        font.pixelSize: 10
                        wrapMode: Text.Wrap
                        lineHeight: 1.3
                    }
                }
            }

            Item {
                id: contentArea
                width: parent.width - nav.width - 14
                height: parent.height

                Item {
                    id: drawersPage
                    anchors.fill: parent
                    visible: win.activeTab === "drawers"

                    Flickable {
                        id: drawerFlick
                        anchors.fill: parent
                        clip: true
                        contentWidth: width
                        contentHeight: drawerColumn.height
                        boundsBehavior: Flickable.StopAtBounds

                        Column {
                            id: drawerColumn
                            width: drawerFlick.width
                            spacing: 10

                            Text {
                                width: parent.width
                                text: ctrl.strings["settings.drawers.desc"] || ""
                                color: ui.inkMuted
                                font.pixelSize: 12
                                wrapMode: Text.Wrap
                                lineHeight: 1.3
                            }

                            Repeater {
                                model: drawerModel

                                delegate: Rectangle {
                                    id: rowCard
                                    width: drawerColumn.width
                                    height: win.expandedId === cardId ? 50 + rowBody.height + 12 : 50
                                    radius: 14
                                    color: ui.cardBg
                                    border.width: 1
                                    border.color: win.expandedId === cardId ? ui.accent : ui.cardBorder

                                    Item {
                                        id: rowHeader
                                        height: 50
                                        width: parent.width

                                        MouseArea {
                                            anchors.fill: parent
                                            onClicked: win.expandedId = (win.expandedId === cardId ? "" : cardId)
                                        }

                                        Row {
                                            anchors.left: parent.left
                                            anchors.leftMargin: 14
                                            anchors.verticalCenter: parent.verticalCenter
                                            spacing: 8

                                            Text {
                                                text: ctrl.strings["module." + cardId] || cardId
                                                color: ui.ink
                                                font.pixelSize: 13
                                                font.bold: true
                                            }
                                            Text {
                                                text: cardId
                                                color: ui.inkSoft
                                                font.pixelSize: 11
                                            }
                                            Rectangle {
                                                visible: autoCollapse
                                                height: 18
                                                width: autoLabel.implicitWidth + 12
                                                radius: 9
                                                color: ui.accentSoft

                                                Text {
                                                    id: autoLabel
                                                    anchors.centerIn: parent
                                                    text: ctrl.strings["drawer.autoBadge"] || ""
                                                    color: ui.accent
                                                    font.pixelSize: 10
                                                }
                                            }
                                        }

                                        Row {
                                            anchors.right: parent.right
                                            anchors.rightMargin: 10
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

                                    Item {
                                        id: rowBody
                                        visible: win.expandedId === cardId
                                        anchors.top: rowHeader.bottom
                                        x: 14
                                        width: parent.width - 28
                                        height: visible ? bodyColumn.height : 0

                                        Column {
                                            id: bodyColumn
                                            x: 0
                                            y: 0
                                            width: parent.width
                                            spacing: 6

                                            Item {
                                                width: parent.width
                                                height: 32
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

                                            Item {
                                                width: parent.width
                                                height: 32
                                                Text {
                                                    anchors.left: parent.left
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    text: ctrl.strings["settings.drawers.delay"] || ""
                                                    color: ui.ink
                                                    font.pixelSize: 12
                                                }
                                                Slider {
                                                    anchors.right: delayLabel.left
                                                    anchors.rightMargin: 10
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: parent.width - 190
                                                    from: 200
                                                    to: 3000
                                                    stepSize: 100
                                                    value: collapseDelay
                                                    onMoved: {
                                                        drawerModel.setProperty(index, "collapseDelay", value)
                                                        ctrl.setBehavior(cardId, "collapseDelay", value)
                                                    }
                                                }
                                                Text {
                                                    id: delayLabel
                                                    anchors.right: parent.right
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: 62
                                                    horizontalAlignment: Text.AlignRight
                                                    text: collapseDelay + " ms"
                                                    color: ui.inkMuted
                                                    font.pixelSize: 11
                                                }
                                            }

                                            Item {
                                                width: parent.width
                                                height: 32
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

                                            Item {
                                                width: parent.width
                                                height: 32
                                                Text {
                                                    anchors.left: parent.left
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    text: ctrl.strings["settings.drawers.threshold"] || ""
                                                    color: ui.ink
                                                    font.pixelSize: 12
                                                }
                                                Slider {
                                                    anchors.right: thresholdLabel.left
                                                    anchors.rightMargin: 10
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: parent.width - 190
                                                    from: 8
                                                    to: 200
                                                    stepSize: 4
                                                    value: swipeThreshold
                                                    onMoved: {
                                                        drawerModel.setProperty(index, "swipeThreshold", value)
                                                        ctrl.setBehavior(cardId, "swipeThreshold", value)
                                                    }
                                                }
                                                Text {
                                                    id: thresholdLabel
                                                    anchors.right: parent.right
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: 62
                                                    horizontalAlignment: Text.AlignRight
                                                    text: swipeThreshold + " px"
                                                    color: ui.inkMuted
                                                    font.pixelSize: 11
                                                }
                                            }

                                            Item {
                                                width: parent.width
                                                height: 32
                                                Text {
                                                    anchors.left: parent.left
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    text: ctrl.strings["settings.drawers.deadzone"] || ""
                                                    color: ui.ink
                                                    font.pixelSize: 12
                                                }
                                                Slider {
                                                    anchors.right: deadzoneLabel.left
                                                    anchors.rightMargin: 10
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: parent.width - 190
                                                    from: 0
                                                    to: 64
                                                    stepSize: 4
                                                    value: touchDeadzone
                                                    onMoved: {
                                                        drawerModel.setProperty(index, "touchDeadzone", value)
                                                        ctrl.setBehavior(cardId, "touchDeadzone", value)
                                                    }
                                                }
                                                Text {
                                                    id: deadzoneLabel
                                                    anchors.right: parent.right
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: 62
                                                    horizontalAlignment: Text.AlignRight
                                                    text: touchDeadzone + " px"
                                                    color: ui.inkMuted
                                                    font.pixelSize: 11
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                Item {
                    id: generalPage
                    anchors.fill: parent
                    visible: win.activeTab === "general"

                    Rectangle {
                        width: parent.width
                        height: generalColumn.height + 36
                        radius: 16
                        color: ui.cardBg
                        border.color: ui.cardBorder
                        border.width: 1

                        Column {
                            id: generalColumn
                            x: 16
                            y: 18
                            width: parent.width - 32
                            spacing: 10

                            Text {
                                text: ctrl.strings["settings.general.appearance"] || ""
                                color: ui.ink
                                font.pixelSize: 14
                                font.bold: true
                            }

                            Row {
                                width: parent.width
                                height: 38
                                spacing: 12

                                Text {
                                    width: 140
                                    height: 38
                                    verticalAlignment: Text.AlignVCenter
                                    text: ctrl.strings["settings.general.language"] || ""
                                    color: ui.ink
                                    font.pixelSize: 12
                                }
                                ComboBox {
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

                            Row {
                                width: parent.width
                                height: 38
                                spacing: 12

                                Text {
                                    width: 140
                                    height: 38
                                    verticalAlignment: Text.AlignVCenter
                                    text: ctrl.strings["settings.general.theme"] || ""
                                    color: ui.ink
                                    font.pixelSize: 12
                                }
                                ComboBox {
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

                            Row {
                                width: parent.width
                                height: 38
                                spacing: 12

                                Text {
                                    width: 140
                                    height: 38
                                    verticalAlignment: Text.AlignVCenter
                                    text: ctrl.strings["settings.general.dock"] || ""
                                    color: ui.ink
                                    font.pixelSize: 12
                                }
                                ComboBox {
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

                            Text {
                                width: parent.width
                                text: ctrl.strings["settings.general.note"] || ""
                                color: ui.inkSoft
                                font.pixelSize: 11
                                wrapMode: Text.Wrap
                                lineHeight: 1.3
                            }
                        }
                    }
                }
            }
        }
    }

    Rectangle {
        id: toast
        visible: false
        z: 100
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 22
        height: 34
        width: toastLabel.implicitWidth + 28
        radius: 12
        color: ui.surfaceSolid
        border.color: ui.cardBorder
        border.width: 1

        Text {
            id: toastLabel
            anchors.centerIn: parent
            text: win.toastText
            color: ui.ink
            font.pixelSize: 12
        }
    }

    Timer {
        id: toastTimer
        interval: 1800
        repeat: false
        onTriggered: toast.visible = false
    }

    Rectangle {
        id: confirmOverlay
        visible: win.confirmVisible
        z: 200
        anchors.fill: parent
        color: ui.overlay

        Rectangle {
            width: 380
            height: 190
            radius: 18
            color: ui.panelBg
            border.color: ui.panelBorder
            border.width: 1
            anchors.centerIn: parent

            Column {
                anchors.fill: parent
                anchors.margins: 22
                spacing: 10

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
                }
                Item { width: 1; height: 6 }
                Item {
                    width: parent.width
                    height: 36

                    Row {
                        anchors.centerIn: parent
                        spacing: 10

                        Button {
                            text: ctrl.strings["settings.unsaved.saveClose"] || ""
                            highlighted: true
                            onClicked: win.saveAndClose()
                        }
                        Button {
                            text: ctrl.strings["settings.unsaved.discard"] || ""
                            onClicked: win.discardAndClose()
                        }
                        Button {
                            text: ctrl.strings["settings.unsaved.cancel"] || ""
                            flat: true
                            onClicked: win.confirmVisible = false
                        }
                    }
                }
            }
        }
    }
}
