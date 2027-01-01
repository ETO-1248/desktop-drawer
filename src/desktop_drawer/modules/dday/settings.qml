import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import RinUI
import DeskDrawerUI

// 官方倒计日模块总控设置片段（RinUI CalendarDatePicker + 新增向导 Modal + 轮换周期）
Column {
    id: root

    property var bridge: null
    property bool syncingControls: false
    readonly property var rotatePresetSecs: [30, 60, 900, 1800, 3600, 43200, 86400]
    spacing: 4

    function t(key, fallback) {
        if (root.bridge && root.bridge.strings && root.bridge.strings[key] !== undefined)
            return root.bridge.strings[key]
        return fallback
    }

    function parseIsoDate(isoStr) {
        if (!isoStr || typeof isoStr !== "string")
            return new Date()
        var parts = isoStr.split("-")
        if (parts.length !== 3)
            return new Date()
        var y = parseInt(parts[0], 10)
        var m = parseInt(parts[1], 10)
        var d = parseInt(parts[2], 10)
        if (isNaN(y) || isNaN(m) || isNaN(d))
            return new Date()
        return new Date(y, m - 1, d)
    }

    function formatIsoDate(dt) {
        if (!dt || isNaN(dt.getTime()))
            return ""
        var y = dt.getFullYear()
        var m = ("0" + (dt.getMonth() + 1)).slice(-2)
        var d = ("0" + dt.getDate()).slice(-2)
        return y + "-" + m + "-" + d
    }

    function presetIndexFor(sec) {
        var idx = rotatePresetSecs.indexOf(sec)
        return idx >= 0 ? idx : rotatePresetSecs.length
    }

    function syncInputs() {
        if (!root.bridge)
            return
        syncingControls = true
        if (!titleInput.activeFocus)
            titleInput.text = root.bridge.activeRawTitle
        datePicker.selectedDate = parseIsoDate(root.bridge.activeTargetDate)
        intervalSpin.value = root.bridge.rotateIntervalSec
        syncingControls = false
    }

    Component.onCompleted: syncInputs()
    onBridgeChanged: syncInputs()

    Connections {
        target: root.bridge
        ignoreUnknownSignals: true
        function onConfigChanged() { root.syncInputs() }
    }

    Text {
        typography: Typography.BodyStrong
        text: root.t("dday.settings.section", "Countdown events")
        bottomPadding: 4
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_edit_20_regular"
        title: root.t("dday.settings.eventTitle", "Event title")

        TextField {
            id: titleInput
            Layout.preferredWidth: 220
            placeholderText: root.t("dday.settings.eventPlaceholder", "")
            onTextEdited: {
                if (root.bridge)
                    root.bridge.setActiveTitle(text)
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_20_regular"
        title: root.t("dday.settings.targetDate", "Target date")
        description: root.t("dday.settings.targetDateDesc", "")

        CalendarDatePicker {
            id: datePicker
            Layout.preferredWidth: 180
            textFormat: "yyyy-MM-dd"
            placeholderText: root.t("dday.settings.pickDate", "Pick a date")
            onDateSelected: (dt) => {
                if (!root.syncingControls && root.bridge) {
                    var iso = root.formatIsoDate(dt)
                    if (iso !== "")
                        root.bridge.setActiveTargetDate(iso)
                }
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_timer_20_regular"
        title: root.t("dday.settings.mode", "Counting mode")

        ScrollComboBox {
            Layout.preferredWidth: 220
            model: [
                root.t("dday.settings.mode.auto", "Auto"),
                root.t("dday.settings.mode.countdown", "Countdown only"),
                root.t("dday.settings.mode.countup", "Count-up only")
            ]
            currentIndex: Math.max(0, ["auto", "countdown", "countup"].indexOf(root.bridge ? root.bridge.activeMode : "auto"))
            onActivated: (index) => {
                if (root.bridge)
                    root.bridge.setActiveMode(["auto", "countdown", "countup"][index])
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_clock_20_regular"
        title: root.t("dday.settings.showTargetDate", "Show target date subtitle")

        Switch {
            checked: root.bridge ? root.bridge.showTargetDate : false
            checkedText: ""
            uncheckedText: ""
            onToggled: if (root.bridge) root.bridge.setShowTargetDate(checked)
        }
    }

    // 多事件自动轮换选项始终显示，附带预设/自定义轮换周期
    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_arrow_sort_20_regular"
        title: root.t("dday.settings.autoRotate", "Auto-cycle multiple events")
        description: root.t("dday.settings.autoRotateDesc", "")

        Switch {
            checked: root.bridge ? root.bridge.autoRotate : false
            checkedText: ""
            uncheckedText: ""
            onToggled: if (root.bridge) root.bridge.setAutoRotate(checked)
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_clock_20_regular"
        title: root.t("dday.settings.rotateInterval", "Rotation interval")
        description: root.t("dday.settings.rotateIntervalDesc", "")

        RowLayout {
            spacing: 8

            ScrollComboBox {
                id: presetCombo
                Layout.preferredWidth: 120
                model: [
                    "30s",
                    "1min",
                    "15min",
                    "30min",
                    "1h",
                    "12h",
                    "24h",
                    root.t("dday.settings.custom", "Custom")
                ]
                currentIndex: root.presetIndexFor(root.bridge ? root.bridge.rotateIntervalSec : 30)
                onActivated: (index) => {
                    if (root.bridge && index < root.rotatePresetSecs.length)
                        root.bridge.setRotateIntervalSec(root.rotatePresetSecs[index])
                }
            }

            SpinBox {
                id: intervalSpin
                Layout.preferredWidth: 124
                from: 5
                to: 86400
                stepSize: 5
                editable: true
                value: root.bridge ? root.bridge.rotateIntervalSec : 30
                onValueModified: {
                    if (!root.syncingControls && root.bridge)
                        root.bridge.setRotateIntervalSec(value)
                }
            }

            Text {
                typography: Typography.Caption
                color: Theme.currentTheme.colors.textSecondaryColor
                text: root.t("dday.settings.secondsUnit", "s")
            }
        }
    }

    // 多事件列表与新增向导入口
    Item { width: 1; height: 6 }

    RowLayout {
        width: parent.width
        spacing: 8

        Text {
            Layout.fillWidth: true
            typography: Typography.BodyStrong
            text: root.t("dday.settings.listTitle", "Events")
        }

        Button {
            icon.name: "ic_fluent_add_20_regular"
            text: root.t("dday.settings.add", "Add event")
            onClicked: {
                addWizardDialogLoader.active = true
                if (addWizardDialogLoader.item)
                    addWizardDialogLoader.item.openFresh()
            }
        }
    }

    Item { width: 1; height: 2 }

    Repeater {
        model: root.bridge ? root.bridge.items : []

        delegate: SettingCard {
            width: root.width
            icon.name: "ic_fluent_timer_20_regular"
            title: modelData.title
            description: modelData.targetDate + "  ·  " + modelData.previewValue

            Button {
                visible: !modelData.active
                text: root.t("dday.settings.select", "Show")
                onClicked: {
                    if (root.bridge)
                        root.bridge.selectEvent(modelData.id)
                }
            }

            Text {
                visible: modelData.active
                Layout.alignment: Qt.AlignVCenter
                typography: Typography.Caption
                color: Theme.currentTheme.colors.textAccentColor
                text: root.t("dday.settings.active", "Active")
            }

            ToolButton {
                visible: (root.bridge ? root.bridge.eventCount : 0) > 1
                flat: true
                icon.name: "ic_fluent_delete_20_regular"
                onClicked: {
                    if (root.bridge)
                        root.bridge.removeEvent(modelData.id)
                }
            }
        }
    }

    // 新增倒计日事件 Modal 向导（按需懒加载，关闭后自动销毁释放日历控件内存）
    Loader {
        id: addWizardDialogLoader
        active: false
        sourceComponent: Dialog {
            id: addWizardDialog
            parent: Overlay.overlay
            anchors.centerIn: parent
            modal: true
            title: root.t("dday.settings.addWizardTitle", "Add Countdown Event")

            function openFresh() {
                wizardTitle.text = ""
                var def = new Date()
                def.setDate(def.getDate() + 30)
                wizardDatePicker.selectedDate = def
                wizardModeCombo.currentIndex = 0
                open()
            }

            onClosed: addWizardDialogLoader.active = false

            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 360
                spacing: 12

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        typography: Typography.BodyStrong
                        text: root.t("dday.settings.eventTitle", "Event title")
                    }

                    TextField {
                        id: wizardTitle
                        Layout.fillWidth: true
                        placeholderText: root.t("dday.settings.eventPlaceholder", "")
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        typography: Typography.BodyStrong
                        text: root.t("dday.settings.targetDate", "Target date")
                    }

                    CalendarDatePicker {
                        id: wizardDatePicker
                        Layout.fillWidth: true
                        textFormat: "yyyy-MM-dd"
                        placeholderText: root.t("dday.settings.pickDate", "Pick a date")
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        typography: Typography.BodyStrong
                        text: root.t("dday.settings.mode", "Counting mode")
                    }

                    ScrollComboBox {
                        id: wizardModeCombo
                        Layout.fillWidth: true
                        model: [
                            root.t("dday.settings.mode.auto", "Auto"),
                            root.t("dday.settings.mode.countdown", "Countdown only"),
                            root.t("dday.settings.mode.countup", "Count-up only")
                        ]
                    }
                }
            }

            footer: DialogButtonBox {
                Button {
                    text: root.t("dday.settings.cancel", "Cancel")
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                    onClicked: addWizardDialog.reject()
                }

                Button {
                    highlighted: true
                    text: root.t("dday.settings.confirmAdd", "Confirm")
                    DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
                    onClicked: {
                        if (root.bridge) {
                            var modes = ["auto", "countdown", "countup"]
                            var mode = modes[Math.max(0, wizardModeCombo.currentIndex)]
                            var iso = root.formatIsoDate(wizardDatePicker.selectedDate)
                            root.bridge.addEventWithMode(wizardTitle.text, iso, mode)
                        }
                        addWizardDialog.accept()
                    }
                }
            }
        }
    }
}
