import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import RinUI

FluentPage {
    id: page

    readonly property var hostWin: Window.window

    title: ctrl.strings["settings.tab.drawers"] || ""
    horizontalPadding: 36
    spacing: 12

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

    // 未保存草稿提示（RinUI 原生 InfoBar）
    InfoBar {
        Layout.fillWidth: true
        visible: ctrl.dirty
        severity: Severity.Warning
        closable: false
        title: ctrl.strings["settings.unsaved"] || ""
        text: ctrl.strings["settings.general.note"] || ""
    }

    Text {
        Layout.fillWidth: true
        typography: Typography.Body
        color: Theme.currentTheme.colors.textSecondaryColor
        wrapMode: Text.Wrap
        text: ctrl.strings["settings.drawers.desc"] || ""
    }

    Column {
        Layout.fillWidth: true
        spacing: 4

        Repeater {
            model: page.hostWin ? page.hostWin.drawerModel : null

            delegate: SettingExpander {
                id: expander

                width: parent.width
                icon.name: page.hostWin ? page.hostWin.moduleIconName(cardId) : "ic_fluent_grid_20_regular"
                title: ctrl.strings["module." + cardId] || cardId
                description: cardId + "/  ·  " + collapseDelay + " ms  ·  " + swipeThreshold + " px"
                    + (autoCollapse ? ("  ·  " + (ctrl.strings["drawer.autoBadge"] || "")) : "")
                expanded: page.hostWin ? (page.hostWin.expandedId === cardId) : false

                Connections {
                    target: page.hostWin
                    function onExpandedIdChanged() {
                        if (page.hostWin && page.hostWin.expandedId === cardId)
                            expander.expanded = true
                    }
                }

                action: [
                    Button {
                        flat: true
                        text: folded
                            ? (ctrl.strings["drawer.unfold"] || "")
                            : (ctrl.strings["drawer.fold"] || "")
                        onClicked: {
                            const next = !folded
                            if (page.hostWin)
                                page.hostWin.drawerModel.setProperty(index, "folded", next)
                            ctrl.setFolded(cardId, next)
                        }
                    },
                    Button {
                        flat: true
                        text: hidden
                            ? (ctrl.strings["drawer.show"] || "")
                            : (ctrl.strings["drawer.hide"] || "")
                        onClicked: {
                            const next = !hidden
                            if (page.hostWin)
                                page.hostWin.drawerModel.setProperty(index, "hidden", next)
                            ctrl.setHidden(cardId, next)
                        }
                    }
                ]

                SettingItem {
                    title: ctrl.strings["settings.drawers.autoCollapse"] || ""

                    Switch {
                        checked: autoCollapse
                        checkedText: ""
                        uncheckedText: ""
                        onToggled: {
                            if (page.hostWin)
                                page.hostWin.drawerModel.setProperty(index, "autoCollapse", checked)
                            ctrl.setBehavior(cardId, "autoCollapse", checked)
                        }
                    }
                }

                SettingItem {
                    title: ctrl.strings["settings.drawers.delay"] || ""

                    Slider {
                        Layout.preferredWidth: 180
                        from: 200
                        to: 3000
                        stepSize: 100
                        value: collapseDelay
                        onMoved: {
                            if (page.hostWin)
                                page.hostWin.drawerModel.setProperty(index, "collapseDelay", value)
                            ctrl.setBehavior(cardId, "collapseDelay", value)
                        }
                    }
                    Text {
                        Layout.preferredWidth: 56
                        horizontalAlignment: Text.AlignRight
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: collapseDelay + " ms"
                    }
                }

                SettingItem {
                    title: ctrl.strings["settings.drawers.allowSwipe"] || ""

                    Switch {
                        checked: allowSwipe
                        checkedText: ""
                        uncheckedText: ""
                        onToggled: {
                            if (page.hostWin)
                                page.hostWin.drawerModel.setProperty(index, "allowSwipe", checked)
                            ctrl.setBehavior(cardId, "allowSwipe", checked)
                        }
                    }
                }

                SettingItem {
                    title: ctrl.strings["settings.drawers.threshold"] || ""

                    Slider {
                        Layout.preferredWidth: 180
                        from: 8
                        to: 200
                        stepSize: 4
                        value: swipeThreshold
                        onMoved: {
                            if (page.hostWin)
                                page.hostWin.drawerModel.setProperty(index, "swipeThreshold", value)
                            ctrl.setBehavior(cardId, "swipeThreshold", value)
                        }
                    }
                    Text {
                        Layout.preferredWidth: 56
                        horizontalAlignment: Text.AlignRight
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: swipeThreshold + " px"
                    }
                }

                SettingItem {
                    title: ctrl.strings["settings.drawers.deadzone"] || ""

                    Slider {
                        Layout.preferredWidth: 180
                        from: 0
                        to: 64
                        stepSize: 4
                        value: touchDeadzone
                        onMoved: {
                            if (page.hostWin)
                                page.hostWin.drawerModel.setProperty(index, "touchDeadzone", value)
                            ctrl.setBehavior(cardId, "touchDeadzone", value)
                        }
                    }
                    Text {
                        Layout.preferredWidth: 56
                        horizontalAlignment: Text.AlignRight
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: touchDeadzone + " px"
                    }
                }
            }
        }
    }
}
