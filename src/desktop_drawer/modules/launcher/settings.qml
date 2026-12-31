import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import RinUI

// 官方启动器模块总控设置片段（由 DrawerDetailPage Loader 注入 bridge）
Column {
    id: root

    property var bridge: null
    spacing: 4

    function t(key, fallback) {
        if (root.bridge && root.bridge.strings && root.bridge.strings[key] !== undefined)
            return root.bridge.strings[key]
        return fallback
    }

    Text {
        typography: Typography.BodyStrong
        text: root.t("launcher.settings.section", "Launcher tiles")
        bottomPadding: 4
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_apps_20_regular"
        title: root.t("launcher.settings.columns", "Tiles per row")

        Slider {
            Layout.preferredWidth: 160
            from: 2
            to: 5
            stepSize: 1
            value: root.bridge ? root.bridge.columns : 4
            onMoved: if (root.bridge) root.bridge.setColumns(Math.round(value))
        }
        Text {
            Layout.preferredWidth: 52
            horizontalAlignment: Text.AlignRight
            typography: Typography.Caption
            color: Theme.currentTheme.colors.textSecondaryColor
            text: (root.bridge ? root.bridge.columns : 4) + root.t("launcher.settings.colUnit", "")
        }
    }

    Item { width: 1; height: 6 }

    RowLayout {
        width: parent.width
        spacing: 8

        Text {
            Layout.fillWidth: true
            typography: Typography.BodyStrong
            text: root.t("launcher.settings.listTitle", "Shortcut list")
        }

        Button {
            icon.name: "ic_fluent_add_20_regular"
            text: root.t("launcher.settings.add", "Add tile")
            onClicked: if (root.bridge) root.bridge.addItem()
        }
    }

    Item { width: 1; height: 2 }

    Repeater {
        model: root.bridge ? root.bridge.editorItems : []

        delegate: Frame {
            id: tileRowFrame
            width: root.width
            hoverable: false
            padding: 12

            property bool targetValid: modelData.valid

            ColumnLayout {
                width: parent.width
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    TextField {
                        Layout.preferredWidth: 150
                        placeholderText: root.t("launcher.settings.labelPlaceholder", "Label")
                        text: modelData.label
                        onTextEdited: if (root.bridge) root.bridge.updateLabel(modelData.index, text)
                    }

                    Rectangle {
                        Layout.alignment: Qt.AlignVCenter
                        implicitHeight: 22
                        implicitWidth: validStatusText.implicitWidth + 14
                        radius: 4
                        color: tileRowFrame.targetValid
                            ? Theme.currentTheme.colors.systemSuccessBackgroundColor
                            : Theme.currentTheme.colors.systemCriticalBackgroundColor

                        Text {
                            id: validStatusText
                            anchors.centerIn: parent
                            typography: Typography.Caption
                            color: tileRowFrame.targetValid
                                ? Theme.currentTheme.colors.systemSuccessColor
                                : Theme.currentTheme.colors.systemCriticalColor
                            text: tileRowFrame.targetValid
                                ? root.t("launcher.settings.valid", "Valid")
                                : root.t("launcher.settings.invalid", "Broken")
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
                    placeholderText: root.t("launcher.settings.targetPlaceholder", "Path / URL / command")
                    text: modelData.target
                    onTextEdited: {
                        if (root.bridge) {
                            root.bridge.updateTarget(modelData.index, text)
                            tileRowFrame.targetValid = root.bridge.isItemValid(modelData.index)
                        }
                    }
                }
            }
        }
    }
}
