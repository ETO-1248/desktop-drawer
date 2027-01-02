import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import RinUI

// 第三方插件管理页（与「抽屉」同级）：支持文件夹 / .zip 压缩包自动校验安装、进入插件控制详情、卸载与清理墓碑
FluentPage {
    id: page

    readonly property var hostWin: Window.window
    property string pendingUninstallId: ""
    property string pendingUninstallName: ""

    title: ctrl.strings["settings.tab.plugins"] || "Plugins"
    horizontalPadding: 36
    spacing: 16

    extraHeaderItems: [
        Button {
            visible: ctrl.dirty
            flat: true
            icon.name: "ic_fluent_arrow_reset_20_regular"
            text: ctrl.strings["settings.unsaved.discard"] || "Discard"
            onClicked: {
                if (page.hostWin)
                    page.hostWin.discardDraft()
            }
        },
        Button {
            highlighted: true
            icon.name: "ic_fluent_save_20_regular"
            text: (ctrl.strings["settings.save"] || "Save") + " (Ctrl+S)"
            onClicked: {
                if (page.hostWin)
                    page.hostWin.saveSettings()
            }
        }
    ]

    // 1. 添加与安装插件卡片（上方标题说明，下方等宽三按钮：文件夹 / .zip 压缩包 / 打开 Plugin 目录）
    Frame {
        Layout.fillWidth: true
        padding: 16

        ColumnLayout {
            width: parent.width
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                spacing: 14

                IconWidget {
                    Layout.alignment: Qt.AlignVCenter
                    icon: "ic_fluent_puzzle_piece_20_regular"
                    size: 20
                    color: Theme.currentTheme.colors.textColor
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2

                    Text {
                        Layout.fillWidth: true
                        typography: Typography.BodyStrong
                        text: ctrl.strings["settings.plugins.installTitle"] || "Add third-party plugin"
                    }

                    Text {
                        Layout.fillWidth: true
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        wrapMode: Text.Wrap
                        text: ctrl.strings["settings.plugins.installDesc"] || "Choose a plugin folder or .zip archive; DeskDrawer validates the manifest and mounts it automatically."
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                Button {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 0
                    highlighted: true
                    icon.name: "ic_fluent_folder_add_20_regular"
                    text: ctrl.strings["settings.plugins.fromFolder"] || "Folder"
                    onClicked: ctrl.installPluginFromFolder()
                }

                Button {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 0
                    icon.name: "ic_fluent_archive_20_regular"
                    text: ctrl.strings["settings.plugins.fromArchive"] || "Archive (.zip)"
                    onClicked: ctrl.installPluginFromArchive()
                }

                Button {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 0
                    icon.name: "ic_fluent_folder_open_20_regular"
                    text: ctrl.strings["settings.plugins.openDir"] || "Open Plugin/"
                    onClicked: ctrl.openPluginDirectory()
                }
            }
        }
    }

    // 1.5 安全加载插件开关（与「通用」页中的同名开关指向同一配置）
    SettingCard {
        Layout.fillWidth: true
        icon.name: "ic_fluent_shield_task_20_regular"
        title: ctrl.strings["settings.plugins.safeLoading"] || "Safe plugin loading"
        description: ctrl.strings["settings.plugins.safeLoadingDesc"] || "Automatically disable a third-party plugin if it fails to load or mount."

        Switch {
            checked: ctrl.safePluginLoading
            checkedText: ""
            uncheckedText: ""
            onToggled: ctrl.setSafePluginLoading(checked)
        }
    }

    // 2. 已安装第三方插件列表（支持启用/禁用、进入插件详情控制页与卸载）
    Column {
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: (ctrl.strings["settings.plugins.installedSection"] || "Installed plugins")
                + " (" + (ctrl.thirdPartyPlugins ? ctrl.thirdPartyPlugins.length : 0) + ")"
            bottomPadding: 4
        }

        SettingCard {
            visible: !ctrl.thirdPartyPlugins || ctrl.thirdPartyPlugins.length === 0
            width: parent.width
            icon.name: "ic_fluent_info_20_regular"
            title: ctrl.strings["settings.plugins.emptyTitle"] || "No third-party plugins installed"
            description: ctrl.strings["settings.plugins.emptyDesc"] || "Install from a folder or .zip archive above. Installed plugins will appear here for configuration and management."
        }

        Repeater {
            model: ctrl.thirdPartyPlugins || []

            delegate: SettingCard {
                readonly property bool pluginEnabled: Boolean(modelData.enabled)
                width: parent.width
                clickable: pluginEnabled
                icon.name: "ic_fluent_plug_connected_20_regular"
                title: modelData.name + (modelData.version ? ("  v" + modelData.version) : "")
                description: (modelData.description ? (modelData.description + "  ·  ") : "")
                    + "Plugin/" + modelData.id + "/"

                onClicked: {
                    if (pluginEnabled && page.hostWin)
                        page.hostWin.openDrawerDetail(modelData.id)
                }

                Rectangle {
                    visible: !pluginEnabled
                    Layout.alignment: Qt.AlignVCenter
                    implicitHeight: 22
                    implicitWidth: disabledBadgeText.implicitWidth + 14
                    radius: 4
                    color: Theme.currentTheme.colors.controlColor

                    Text {
                        id: disabledBadgeText
                        anchors.centerIn: parent
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: ctrl.strings["settings.plugins.disabledBadge"] || "Disabled"
                    }
                }

                Rectangle {
                    visible: pluginEnabled && Boolean(modelData.hidden)
                    Layout.alignment: Qt.AlignVCenter
                    implicitHeight: 22
                    implicitWidth: hiddenBadgeText.implicitWidth + 14
                    radius: 4
                    color: Theme.currentTheme.colors.controlColor

                    Text {
                        id: hiddenBadgeText
                        anchors.centerIn: parent
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: ctrl.strings["drawer.hiddenBadge"] || "Hidden"
                    }
                }

                Switch {
                    checked: pluginEnabled
                    checkedText: ""
                    uncheckedText: ""
                    onToggled: ctrl.setThirdPartyPluginEnabled(modelData.id, checked)
                }

                Button {
                    enabled: pluginEnabled
                    text: ctrl.strings["settings.plugins.configure"] || "Configure"
                    onClicked: {
                        if (pluginEnabled && page.hostWin)
                            page.hostWin.openDrawerDetail(modelData.id)
                    }
                }

                ToolButton {
                    flat: true
                    enabled: pluginEnabled
                    icon.name: "ic_fluent_arrow_clockwise_20_regular"
                    onClicked: {
                        if (ctrl.reloadThirdPartyPlugin(modelData.id)) {
                            if (typeof settingsHost !== "undefined" && settingsHost)
                                settingsHost.reclaimMemory(false)
                        }
                    }
                }

                ToolButton {
                    flat: true
                    icon.name: "ic_fluent_delete_20_regular"
                    onClicked: {
                        page.pendingUninstallId = modelData.id
                        page.pendingUninstallName = modelData.name || modelData.id
                        uninstallDialogLoader.active = true
                        if (uninstallDialogLoader.item)
                            uninstallDialogLoader.item.open()
                    }
                }
            }
        }
    }

    // 3. 异常 / 拒载插件记录（墓碑）
    Column {
        visible: ctrl.pluginTombstones && ctrl.pluginTombstones.length > 0
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.plugins.tombstoneSection"] || "Rejected / failed plugins"
            bottomPadding: 4
        }

        Repeater {
            model: ctrl.pluginTombstones || []

            delegate: SettingCard {
                width: parent.width
                icon.name: "ic_fluent_warning_20_regular"
                title: modelData.pluginId + "  [" + modelData.reason + "]"
                description: modelData.detail || ""

                Button {
                    text: ctrl.strings["settings.plugins.clearTombstone"] || "Dismiss"
                    onClicked: ctrl.clearPluginTombstone(modelData.key)
                }
            }
        }
    }

    // 卸载确认弹窗（按需懒加载，关闭即销毁）
    Loader {
        id: uninstallDialogLoader
        active: false
        sourceComponent: Dialog {
            id: uninstallDialog
            parent: Overlay.overlay
            anchors.centerIn: parent
            modal: true
            title: ctrl.strings["settings.plugins.uninstallTitle"] || "Uninstall plugin"

            onClosed: uninstallDialogLoader.active = false

            Text {
                Layout.fillWidth: true
                Layout.preferredWidth: 360
                typography: Typography.Body
                wrapMode: Text.Wrap
                color: Theme.currentTheme.colors.textSecondaryColor
                text: (ctrl.strings["settings.plugins.uninstallDesc"] || "Remove plugin folder? User config under data/plugins/ will be preserved.")
                    + "\n\n" + page.pendingUninstallName + " (" + page.pendingUninstallId + ")"
            }

            footer: DialogButtonBox {
                Button {
                    text: ctrl.strings["settings.unsaved.cancel"] || "Cancel"
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                    onClicked: uninstallDialog.reject()
                }
                Button {
                    highlighted: true
                    text: ctrl.strings["settings.plugins.uninstallConfirm"] || "Uninstall"
                    DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
                    onClicked: {
                        const pid = page.pendingUninstallId
                        uninstallDialog.accept()
                        if (pid)
                            ctrl.uninstallThirdPartyPlugin(pid)
                    }
                }
            }
        }
    }
}
