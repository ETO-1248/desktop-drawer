import QtQuick
import QtQuick.Layouts
import RinUI

// RinUI Fluent 风格系统托盘右键菜单（跟随主题与全局字体，点击外部或按 Esc 自动关闭）
Window {
    id: win
    objectName: "trayMenuWindow"

    flags: Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint | Qt.WindowStaysOnTopHint
    color: "transparent"
    visible: false

    readonly property int shadowPad: 12
    width: Math.max(180, menuContent.implicitWidth + 10) + shadowPad * 2
    height: menuContent.implicitHeight + 12 + shadowPad * 2

    function syncMenuFont() {
        if (ctrl && ctrl.effectiveAppFont)
            Utils.fontFamily = ctrl.effectiveAppFont
    }

    Component.onCompleted: syncMenuFont()

    Connections {
        target: ctrl
        function onFontChanged() { win.syncMenuFont() }
    }

    onVisibleChanged: {
        if (visible) {
            syncMenuFont()
            openAnim.restart()
            keyScope.forceActiveFocus()
        }
    }

    onActiveChanged: {
        if (!active && visible)
            visible = false
    }

    Item {
        id: keyScope
        anchors.fill: parent
        focus: true
        Keys.onEscapePressed: win.visible = false
    }

    // 弹出阴影层 + Fluent 圆角菜单表面
    Rectangle {
        id: menuSurface
        x: win.shadowPad
        y: win.shadowPad
        width: win.width - win.shadowPad * 2
        height: win.height - win.shadowPad * 2
        radius: Theme.currentTheme.appearance.windowRadius
        color: Theme.currentTheme.colors.backgroundAcrylicColor
        border.width: 1
        border.color: Theme.currentTheme.colors.flyoutBorderColor

        layer.enabled: true
        layer.effect: Shadow {
            style: "flyout"
            source: menuSurface
        }

        transform: Translate {
            id: slideOffset
            y: 0
        }

        ParallelAnimation {
            id: openAnim
            NumberAnimation {
                target: menuSurface
                property: "opacity"
                from: 0.0
                to: 1.0
                duration: 130
                easing.type: Easing.OutCubic
            }
            NumberAnimation {
                target: slideOffset
                property: "y"
                from: 8
                to: 0
                duration: 150
                easing.type: Easing.OutCubic
            }
        }

        ColumnLayout {
            id: menuContent
            anchors.fill: parent
            anchors.margins: 5
            spacing: 2

            // 菜单项 1：打开设置
            Rectangle {
                id: openItem
                Layout.fillWidth: true
                implicitWidth: openRow.implicitWidth + 28
                implicitHeight: 34
                radius: Theme.currentTheme.appearance.buttonRadius
                color: openMouse.pressed
                    ? Theme.currentTheme.colors.subtleTertiaryColor
                    : (openMouse.containsMouse
                        ? Theme.currentTheme.colors.subtleSecondaryColor
                        : "transparent")

                Behavior on color { ColorAnimation { duration: 120; easing.type: Easing.OutQuart } }

                RowLayout {
                    id: openRow
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.leftMargin: 12
                    anchors.rightMargin: 14
                    spacing: 10

                    IconWidget {
                        icon: "ic_fluent_settings_20_regular"
                        size: 16
                        color: Theme.currentTheme.colors.textColor
                    }

                    Text {
                        Layout.fillWidth: true
                        typography: Typography.Body
                        wrapMode: Text.NoWrap
                        text: ctrl.strings["tray.openSettings"] || "打开设置"
                        color: Theme.currentTheme.colors.textColor
                    }
                }

                MouseArea {
                    id: openMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        win.visible = false
                        trayHost.openSettings()
                    }
                }
            }

            // 分隔线
            Rectangle {
                Layout.fillWidth: true
                Layout.leftMargin: 8
                Layout.rightMargin: 8
                Layout.topMargin: 2
                Layout.bottomMargin: 2
                implicitHeight: 1
                color: Theme.currentTheme.colors.dividerBorderColor
            }

            // 菜单项 2：退出程序
            Rectangle {
                id: quitItem
                Layout.fillWidth: true
                implicitWidth: quitRow.implicitWidth + 28
                implicitHeight: 34
                radius: Theme.currentTheme.appearance.buttonRadius
                color: quitMouse.pressed
                    ? Theme.currentTheme.colors.subtleTertiaryColor
                    : (quitMouse.containsMouse
                        ? Theme.currentTheme.colors.subtleSecondaryColor
                        : "transparent")

                Behavior on color { ColorAnimation { duration: 120; easing.type: Easing.OutQuart } }

                RowLayout {
                    id: quitRow
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.leftMargin: 12
                    anchors.rightMargin: 14
                    spacing: 10

                    IconWidget {
                        icon: "ic_fluent_arrow_exit_20_regular"
                        size: 16
                        color: Theme.currentTheme.colors.textColor
                    }

                    Text {
                        Layout.fillWidth: true
                        typography: Typography.Body
                        wrapMode: Text.NoWrap
                        text: ctrl.strings["tray.quit"] || "退出程序"
                        color: Theme.currentTheme.colors.textColor
                    }
                }

                MouseArea {
                    id: quitMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        win.visible = false
                        trayHost.quitApp()
                    }
                }
            }
        }
    }
}
