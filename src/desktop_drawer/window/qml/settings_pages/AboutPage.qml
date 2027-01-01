import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import RinUI

// 关于页面：左置应用图标 + 右侧简介、版本与检查更新、等宽三钮（GitHub 仓库/问题反馈/开源许可证）+ B 站主页、可折叠开源声明与自动检查更新
FluentPage {
    id: page

    readonly property var hostWin: Window.window
    property bool openSourceExpanded: false

    function openLicenseDialog() {
        licenseDialogLoader.active = true
        if (licenseDialogLoader.item)
            licenseDialogLoader.item.open()
    }

    title: ctrl.strings["settings.tab.about"] || "About"
    horizontalPadding: 36
    spacing: 16

    Connections {
        target: ctrl
        ignoreUnknownSignals: true
        function onUpdateCheckFinished(ok, message) {
            if (page.hostWin && page.hostWin.showToast)
                page.hostWin.showToast(ok ? "success" : "warning", message, "", 2400)
        }
    }

    // 1. 应用横幅卡片：图标靠最左端，应用名、版本标签与简介排在图标右端
    Frame {
        Layout.fillWidth: true
        padding: 18

        RowLayout {
            width: parent.width
            spacing: 18

            Rectangle {
                Layout.preferredWidth: 68
                Layout.preferredHeight: 68
                Layout.alignment: Qt.AlignVCenter
                radius: 16
                color: Theme.currentTheme.colors.subtleSecondaryColor
                border.width: 1
                border.color: Theme.currentTheme.colors.cardBorderColor

                Image {
                    anchors.centerIn: parent
                    width: 52
                    height: 52
                    source: ctrl.appIconUrl
                    sourceSize.width: 104
                    sourceSize.height: 104
                    fillMode: Image.PreserveAspectFit
                    smooth: true
                    mipmap: true
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter
                spacing: 6

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Text {
                        typography: Typography.Subtitle
                        text: "DeskDrawer"
                    }

                    Rectangle {
                        Layout.alignment: Qt.AlignVCenter
                        implicitHeight: 22
                        implicitWidth: verPillText.implicitWidth + 14
                        radius: 6
                        color: Qt.alpha(Theme.currentTheme.colors.primaryColor, 0.16)

                        Text {
                            id: verPillText
                            anchors.centerIn: parent
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textAccentColor
                            text: "v" + ctrl.appVersion
                        }
                    }

                    Rectangle {
                        Layout.alignment: Qt.AlignVCenter
                        implicitHeight: 22
                        implicitWidth: mitPillText.implicitWidth + 14
                        radius: 6
                        color: Theme.currentTheme.colors.subtleSecondaryColor

                        Text {
                            id: mitPillText
                            anchors.centerIn: parent
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            text: "MIT License"
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    typography: Typography.Body
                    color: Theme.currentTheme.colors.textSecondaryColor
                    wrapMode: Text.Wrap
                    text: ctrl.strings["settings.about.desc"] || "A non-intrusive, modular desktop drawer suite built for teaching displays and PCs."
                }
            }
        }
    }

    // 2. 版本信息与检查更新卡片
    Frame {
        Layout.fillWidth: true
        padding: 16

        ColumnLayout {
            width: parent.width
            spacing: 12

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        typography: Typography.BodyStrong
                        text: (ctrl.strings["settings.about.versionLabel"] || "Version") + ": v" + ctrl.appVersion
                    }

                    Text {
                        Layout.fillWidth: true
                        typography: Typography.Caption
                        color: ctrl.updateAvailable
                            ? Theme.currentTheme.colors.textAccentColor
                            : Theme.currentTheme.colors.textSecondaryColor
                        text: ctrl.updateStatusText !== ""
                            ? ctrl.updateStatusText
                            : (ctrl.strings["settings.about.statusIdle"] || "Click Check for Updates to query GitHub")
                    }
                }

                Button {
                    visible: ctrl.updateAvailable
                    icon.name: "ic_fluent_open_20_regular"
                    text: ctrl.strings["settings.about.downloadUpdate"] || "Open Release"
                    onClicked: ctrl.openExternalUrl(ctrl.updateReleaseUrl)
                }

                Button {
                    highlighted: true
                    enabled: !ctrl.checkingUpdates
                    icon.name: "ic_fluent_arrow_sync_20_regular"
                    text: ctrl.checkingUpdates
                        ? (ctrl.strings["settings.about.checking"] || "Checking…")
                        : (ctrl.strings["settings.about.checkUpdates"] || "Check for Updates")
                    onClicked: ctrl.checkUpdatesNow()
                }
            }

            Rectangle {
                Layout.fillWidth: true
                height: 1
                color: Theme.currentTheme.colors.dividerBorderColor
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 24

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2

                    Text {
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: ctrl.strings["settings.about.buildCommit"] || "Build Commit"
                    }

                    Text {
                        typography: Typography.Body
                        text: ctrl.buildCommit
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2

                    Text {
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: ctrl.strings["settings.about.runtime"] || "Runtime"
                    }

                    Text {
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                        typography: Typography.Body
                        text: ctrl.runtimeSummary
                    }
                }
            }
        }
    }

    // 3. 等宽等高三按钮（GitHub 仓库 / 问题反馈 / 开源许可证）+ B 站主页入口
    ColumnLayout {
        Layout.fillWidth: true
        spacing: 8

        GridLayout {
            Layout.fillWidth: true
            columns: 3
            columnSpacing: 8

            Button {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                implicitHeight: 36
                onClicked: ctrl.openExternalUrl(ctrl.githubRepoUrl)
                contentItem: RowLayout {
                    spacing: 8

                    Item { Layout.fillWidth: true }

                    Image {
                        Layout.preferredWidth: 16
                        Layout.preferredHeight: 16
                        source: ctrl.githubIconUrl
                        fillMode: Image.PreserveAspectFit
                        smooth: true
                        mipmap: true
                    }

                    Text {
                        typography: Typography.Body
                        color: Theme.currentTheme.colors.textColor
                        text: ctrl.strings["settings.about.githubHome"] || "GitHub Repository"
                    }

                    Item { Layout.fillWidth: true }
                }
            }

            Button {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                implicitHeight: 36
                icon.name: "ic_fluent_open_20_regular"
                text: ctrl.strings["settings.about.bilibiliHome"] || "Bilibili Homepage"
                onClicked: ctrl.openExternalUrl(ctrl.bilibiliUrl)
            }

            Button {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                implicitHeight: 36
                icon.name: "ic_fluent_document_20_regular"
                text: ctrl.strings["settings.about.viewLicense"] || "Open Source License"
                onClicked: page.openLicenseDialog()
            }
        }

        Button {
            Layout.fillWidth: true
            implicitHeight: 36
            icon.name: "ic_fluent_bug_20_regular"
            text: ctrl.strings["settings.about.issues"] || "Feedback & Issues"
            onClicked: ctrl.openExternalUrl(ctrl.githubIssuesUrl)
        }
    }

    // 4. 开源许可证与使用的开源项目（可折叠卡片，默认折叠，仅保留展开/收起箭头）
    Column {
        Layout.fillWidth: true
        spacing: 4

        Item {
            width: parent.width
            implicitHeight: openSourceHeaderCard.implicitHeight

            SettingCard {
                id: openSourceHeaderCard
                width: parent.width
                icon.name: "ic_fluent_code_20_regular"
                title: ctrl.strings["settings.about.openSourceSection"] || "License & Open Source Projects"
                description: ctrl.strings["settings.about.openSourceSummary"] || "Click to expand MIT license and third-party open-source projects"

                IconWidget {
                    icon: page.openSourceExpanded
                        ? "ic_fluent_chevron_up_20_regular"
                        : "ic_fluent_chevron_down_20_regular"
                    size: 16
                    color: Theme.currentTheme.colors.textSecondaryColor
                }
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: page.openSourceExpanded = !page.openSourceExpanded
            }
        }

        Column {
            visible: page.openSourceExpanded
            width: parent.width
            leftPadding: 14
            spacing: 4

            SettingCard {
                width: parent.width - parent.leftPadding
                icon.name: "ic_fluent_document_20_regular"
                title: ctrl.strings["settings.about.licenseTitle"] || "MIT License"
                description: "Copyright (c) 2026 ETO-1248 · " + (ctrl.strings["settings.about.licenseDesc"] || "Free & open-source software")

                Button {
                    text: ctrl.strings["settings.about.readLicenseBtn"] || "View License"
                    onClicked: page.openLicenseDialog()
                }
            }

            Repeater {
                model: page.openSourceExpanded ? ctrl.thirdPartyProjects : []

                delegate: SettingCard {
                    width: parent.width - parent.leftPadding
                    icon.name: "ic_fluent_code_20_regular"
                    title: modelData.name + "  (" + modelData.license + ")"
                    description: modelData.desc

                    Button {
                        icon.name: "ic_fluent_open_20_regular"
                        text: ctrl.strings["settings.about.visitProject"] || "Website"
                        onClicked: ctrl.openExternalUrl(modelData.url)
                    }
                }
            }
        }
    }

    // 5. 更新设置
    Column {
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.about.updateSection"] || "Updates"
            bottomPadding: 4
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_rocket_20_regular"
            title: ctrl.strings["settings.about.autoCheck"] || "Check for updates on startup"
            description: ctrl.strings["settings.about.autoCheckDesc"] || ""

            Switch {
                checked: ctrl.autoCheckUpdates
                checkedText: ""
                uncheckedText: ""
                onToggled: ctrl.setAutoCheckUpdates(checked)
            }
        }
    }

    // 6. 底部版权说明
    Text {
        Layout.fillWidth: true
        Layout.topMargin: 4
        Layout.bottomMargin: 8
        horizontalAlignment: Text.AlignHCenter
        typography: Typography.Caption
        color: Theme.currentTheme.colors.textSecondaryColor
        text: "Copyright © 2026 ETO-1248 · DeskDrawer · MIT License"
    }

    // 开源许可证全文弹窗（按需懒加载，关闭后自动销毁）
    Loader {
        id: licenseDialogLoader
        active: false
        sourceComponent: Dialog {
            id: licenseDialog
            parent: Overlay.overlay
            anchors.centerIn: parent
            modal: true
            title: ctrl.strings["settings.about.viewLicense"] || "MIT License"

            onClosed: licenseDialogLoader.active = false

            ScrollView {
                Layout.fillWidth: true
                Layout.preferredWidth: 480
                Layout.preferredHeight: 300
                clip: true

                TextArea {
                    readOnly: true
                    wrapMode: Text.Wrap
                    text: ctrl.licenseText
                }
            }

            footer: DialogButtonBox {
                Button {
                    highlighted: true
                    text: ctrl.strings["settings.about.closeDialog"] || "Close"
                    DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
                    onClicked: licenseDialog.accept()
                }
            }
        }
    }
}
