import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import RinUI

// 严格遵循 Windows 11「设置」页面排版：大标题 + 右上主操作 + 分组小标题 + 紧密堆叠原生 SettingCard（点击 > 进入子页）
FluentPage {
    id: page

    readonly property var hostWin: Window.window
    property int filterMode: 0 // 0=all, 1=visible, 2=hidden, 3=autoCollapse

    title: ctrl.strings["settings.tab.drawers"] || ""
    horizontalPadding: 36
    spacing: 16

    function matchesFilter(isHidden, isAuto) {
        if (filterMode === 1)
            return !isHidden
        if (filterMode === 2)
            return isHidden
        if (filterMode === 3)
            return isAuto
        return true
    }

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

    InfoBar {
        Layout.fillWidth: true
        visible: ctrl.dirty
        severity: Severity.Warning
        closable: false
        title: ctrl.strings["settings.unsaved"] || ""
        text: ctrl.strings["settings.general.note"] || ""
    }

    // 快捷批量控制卡（Win11 设置顶部操作卡片）
    SettingCard {
        Layout.fillWidth: true
        icon.name: "ic_fluent_panel_right_20_regular"
        title: ctrl.strings["settings.drawers.batchTitle"] || "All drawers"
        description: ctrl.strings["settings.drawers.batchDesc"] || ""

        Button {
            icon.name: "ic_fluent_panel_right_expand_20_regular"
            text: ctrl.strings["drawer.expandAll"] || "Expand All"
            onClicked: ctrl.expandAll()
        }

        Button {
            icon.name: "ic_fluent_panel_right_20_regular"
            text: ctrl.strings["drawer.foldAll"] || "Fold All"
            onClicked: ctrl.foldAll()
        }
    }

    // 分组：独立抽屉列表
    Column {
        Layout.fillWidth: true
        spacing: 4

        RowLayout {
            width: parent.width
            spacing: 12

            Text {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter
                typography: Typography.BodyStrong
                text: ctrl.strings["settings.drawers.listSection"] || "Individual drawers"
            }

            ComboBox {
                Layout.preferredWidth: 132
                model: [
                    ctrl.strings["settings.filter.all"] || "All",
                    ctrl.strings["settings.filter.visible"] || "Visible",
                    ctrl.strings["settings.filter.hidden"] || "Hidden",
                    ctrl.strings["settings.filter.auto"] || "Auto-collapse"
                ]
                currentIndex: page.filterMode
                onActivated: (index) => page.filterMode = index
            }
        }

        Item { width: 1; height: 2 }

        Repeater {
            model: page.hostWin ? page.hostWin.drawerModel : null

            delegate: SettingCard {
                visible: page.matchesFilter(hidden, autoCollapse)
                width: parent.width
                clickable: true
                icon.name: page.hostWin ? page.hostWin.moduleIconName(cardId) : "ic_fluent_grid_20_regular"
                title: ctrl.strings["module." + cardId] || cardId
                description: cardId + "/  ·  " + collapseDelay + " ms  ·  " + swipeThreshold + " px"

                onClicked: {
                    if (page.hostWin)
                        page.hostWin.openDrawerDetail(cardId)
                }

                Rectangle {
                    visible: autoCollapse
                    Layout.alignment: Qt.AlignVCenter
                    implicitHeight: 22
                    implicitWidth: autoText.implicitWidth + 14
                    radius: 4
                    color: Qt.alpha(Theme.currentTheme.colors.primaryColor, 0.16)

                    Text {
                        id: autoText
                        anchors.centerIn: parent
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textAccentColor
                        text: ctrl.strings["drawer.autoBadge"] || "Auto-collapse"
                    }
                }

                Rectangle {
                    visible: folded
                    Layout.alignment: Qt.AlignVCenter
                    implicitHeight: 22
                    implicitWidth: foldedText.implicitWidth + 14
                    radius: 4
                    color: Theme.currentTheme.colors.systemCautionBackgroundColor

                    Text {
                        id: foldedText
                        anchors.centerIn: parent
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.systemCautionColor
                        text: ctrl.strings["drawer.foldedBadge"] || "Folded"
                    }
                }

                Rectangle {
                    visible: hidden
                    Layout.alignment: Qt.AlignVCenter
                    implicitHeight: 22
                    implicitWidth: hiddenText.implicitWidth + 14
                    radius: 4
                    color: Theme.currentTheme.colors.controlColor

                    Text {
                        id: hiddenText
                        anchors.centerIn: parent
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: ctrl.strings["drawer.hiddenBadge"] || "Hidden"
                    }
                }
            }
        }
    }
}
