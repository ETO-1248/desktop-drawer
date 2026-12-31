import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import RinUI

// 官方倒计日模块总控设置片段（由 DrawerDetailPage Loader 注入 bridge）
Column {
    id: root

    property var bridge: null
    property bool dateError: false
    spacing: 4

    function t(key, fallback) {
        if (root.bridge && root.bridge.strings && root.bridge.strings[key] !== undefined)
            return root.bridge.strings[key]
        return fallback
    }

    function syncInputs() {
        if (!root.bridge)
            return
        if (!titleInput.activeFocus)
            titleInput.text = root.bridge.activeRawTitle
        if (!dateInput.activeFocus)
            dateInput.text = root.bridge.activeTargetDate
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
        description: root.dateError
            ? root.t("dday.settings.invalidDate", "Use YYYY-MM-DD format")
            : root.t("dday.settings.targetDateDesc", "")

        TextField {
            id: dateInput
            Layout.preferredWidth: 160
            placeholderText: "YYYY-MM-DD"
            onTextEdited: {
                if (root.bridge)
                    root.dateError = !root.bridge.setActiveTargetDate(text)
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_timer_20_regular"
        title: root.t("dday.settings.mode", "Counting mode")

        ComboBox {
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

    SettingCard {
        visible: (root.bridge ? root.bridge.eventCount : 0) > 1
        width: parent.width
        icon.name: "ic_fluent_arrow_sort_20_regular"
        title: root.t("dday.settings.autoRotate", "Auto-cycle multiple events")

        Switch {
            checked: root.bridge ? root.bridge.autoRotate : false
            checkedText: ""
            uncheckedText: ""
            onToggled: if (root.bridge) root.bridge.setAutoRotate(checked)
        }
    }

    // 多事件列表与新增入口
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
                if (root.bridge) {
                    root.dateError = false
                    root.bridge.addEvent("", "")
                }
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
                    root.dateError = false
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
}
