import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import RinUI

// 官方资讯/公告模块总控设置片段（由 DrawerDetailPage Loader 注入 bridge）
Column {
    id: root

    property var bridge: null
    spacing: 4

    readonly property var levelKeys: ["info", "success", "warning", "urgent"]

    function t(key, fallback) {
        if (root.bridge && root.bridge.strings && root.bridge.strings[key] !== undefined)
            return root.bridge.strings[key]
        return fallback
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
            Layout.preferredWidth: 170
            from: 1
            to: 6
            stepSize: 1
            value: root.bridge ? root.bridge.maxVisible : 3
            onMoved: if (root.bridge) root.bridge.setMaxVisible(Math.round(value))
        }
        Text {
            Layout.preferredWidth: 52
            horizontalAlignment: Text.AlignRight
            typography: Typography.Caption
            color: Theme.currentTheme.colors.textSecondaryColor
            text: (root.bridge ? root.bridge.maxVisible : 3) + root.t("news.settings.countUnit", "")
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

                    ComboBox {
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
