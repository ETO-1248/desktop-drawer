import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import RinUI
import DeskDrawerUI

// 官方资讯/公告模块总控设置片段（含多页自动轮换与可自定义轮换间隔）
Column {
    id: root

    property var bridge: null
    property bool syncingControls: false
    readonly property var levelKeys: ["info", "success", "warning", "urgent"]
    readonly property var rotatePresetSecs: [30, 60, 900, 1800, 3600, 43200, 86400]
    spacing: 4

    function t(key, fallback) {
        if (root.bridge && root.bridge.strings && root.bridge.strings[key] !== undefined)
            return root.bridge.strings[key]
        return fallback
    }

    function presetIndexFor(sec) {
        var idx = rotatePresetSecs.indexOf(sec)
        return idx >= 0 ? idx : rotatePresetSecs.length
    }

    function syncControls() {
        if (!root.bridge)
            return
        syncingControls = true
        intervalSpin.value = root.bridge.rotateIntervalSec
        syncingControls = false
    }

    Component.onCompleted: syncControls()
    onBridgeChanged: syncControls()

    Connections {
        target: root.bridge
        ignoreUnknownSignals: true
        function onConfigChanged() { root.syncControls() }
    }

    Text {
        typography: Typography.BodyStrong
        text: root.t("news.settings.section", "Announcements")
        bottomPadding: 4
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_megaphone_20_regular"
        title: root.t("news.settings.maxVisible", "Max visible items")

        Slider {
            id: maxVisibleSlider
            Layout.preferredWidth: 170
            from: 1
            to: 6
            stepSize: 1
            snapMode: Slider.SnapOnRelease
            Component.onCompleted: value = root.bridge ? root.bridge.maxVisible : 3

            Connections {
                target: root
                function onBridgeChanged() {
                    if (!maxVisibleSlider.pressed && root.bridge)
                        maxVisibleSlider.value = root.bridge.maxVisible
                }
            }
            Connections {
                target: root.bridge
                ignoreUnknownSignals: true
                function onConfigChanged() {
                    if (!maxVisibleSlider.pressed && root.bridge)
                        maxVisibleSlider.value = root.bridge.maxVisible
                }
            }

            onMoved: {
                if (!pressed && root.bridge)
                    root.bridge.setMaxVisible(Math.round(value))
            }
            onPressedChanged: {
                if (!pressed && root.bridge)
                    root.bridge.setMaxVisible(Math.round(value))
            }
        }
        Text {
            Layout.preferredWidth: 52
            horizontalAlignment: Text.AlignRight
            typography: Typography.Caption
            color: Theme.currentTheme.colors.textSecondaryColor
            text: Math.round(maxVisibleSlider.value) + root.t("news.settings.countUnit", "")
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_arrow_sort_20_regular"
        title: root.t("news.settings.autoRotate", "Auto-cycle announcements")
        description: root.t("news.settings.autoRotateDesc", "")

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
        title: root.t("news.settings.rotateInterval", "Rotation interval")
        description: root.t("news.settings.rotateIntervalDesc", "")

        RowLayout {
            spacing: 8

            ScrollComboBox {
                Layout.preferredWidth: 120
                model: [
                    "30s",
                    "1min",
                    "15min",
                    "30min",
                    "1h",
                    "12h",
                    "24h",
                    root.t("news.settings.custom", "Custom")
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
                text: root.t("news.settings.secondsUnit", "s")
            }
        }
    }

    Item { width: 1; height: 6 }

    RowLayout {
        width: parent.width
        spacing: 8

        Text {
            Layout.fillWidth: true
            typography: Typography.BodyStrong
            text: root.t("news.settings.listTitle", "Announcement list")
        }

        Button {
            icon.name: "ic_fluent_add_20_regular"
            text: root.t("news.settings.add", "Add notice")
            onClicked: if (root.bridge) root.bridge.addItem()
        }
    }

    Item { width: 1; height: 2 }

    Repeater {
        model: root.bridge ? root.bridge.editorItems : []

        delegate: Frame {
            width: root.width
            hoverable: false
            padding: 12

            ColumnLayout {
                width: parent.width
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    TextField {
                        Layout.preferredWidth: 110
                        placeholderText: root.t("news.settings.tagPlaceholder", "Tag")
                        text: modelData.tag
                        onTextEdited: if (root.bridge) root.bridge.updateTag(modelData.index, text)
                    }

                    ScrollComboBox {
                        Layout.preferredWidth: 140
                        model: [
                            root.t("news.settings.level.info", "Info"),
                            root.t("news.settings.level.success", "Tip"),
                            root.t("news.settings.level.warning", "Caution"),
                            root.t("news.settings.level.urgent", "Urgent")
                        ]
                        currentIndex: Math.max(0, root.levelKeys.indexOf(modelData.level))
                        onActivated: (idx) => {
                            if (root.bridge)
                                root.bridge.updateLevel(modelData.index, root.levelKeys[idx])
                        }
                    }

                    Item { Layout.fillWidth: true }

                    ToolButton {
                        flat: true
                        enabled: modelData.index > 0
                        icon.name: "ic_fluent_arrow_up_20_regular"
                        onClicked: if (root.bridge) root.bridge.moveItem(modelData.index, -1)
                    }

                    ToolButton {
                        flat: true
                        enabled: root.bridge && modelData.index < root.bridge.itemCount - 1
                        icon.name: "ic_fluent_arrow_down_20_regular"
                        onClicked: if (root.bridge) root.bridge.moveItem(modelData.index, 1)
                    }

                    ToolButton {
                        flat: true
                        icon.name: "ic_fluent_delete_20_regular"
                        onClicked: if (root.bridge) root.bridge.removeItem(modelData.index)
                    }
                }

                TextField {
                    Layout.fillWidth: true
                    placeholderText: root.t("news.settings.textPlaceholder", "Announcement text...")
                    text: modelData.text
                    onTextEdited: if (root.bridge) root.bridge.updateText(modelData.index, text)
                }
            }
        }
    }
}
