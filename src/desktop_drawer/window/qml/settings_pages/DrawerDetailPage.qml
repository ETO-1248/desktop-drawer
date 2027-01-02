import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import RinUI
import DeskDrawerUI

// 严格遵循 Windows 11「设置」子页排版：大标题 + 右上保存 + 分组小标题 + 紧密堆叠 SettingCard（左上 ← 返回列表）
FluentPage {
    id: page

    readonly property var hostWin: Window.window
    property string fixedCardId: ""
    readonly property string targetCardId: fixedCardId !== "" ? fixedCardId : (hostWin ? hostWin.selectedCardId : "")
    readonly property string moduleSettingsUrl: targetCardId ? ctrl.cardSettingsUrl(targetCardId) : ""
    readonly property var moduleSettingsBridge: targetCardId ? ctrl.cardSettingsBridge(targetCardId) : null

    property bool autoCollapse: false
    property int collapseDelay: 800
    property bool allowSwipe: true
    property int swipeThreshold: 48
    property int touchDeadzone: 12
    property bool folded: false
    property bool hidden: false

    function syncFromController() {
        if (!hostWin || !targetCardId)
            return
        const card = hostWin.findCardData(targetCardId)
        if (!card)
            return
        autoCollapse = Boolean(card.autoCollapse)
        if (typeof delaySlider !== "undefined" && delaySlider && !delaySlider.pressed) {
            collapseDelay = Number(card.collapseDelay)
            delaySlider.value = collapseDelay
        }
        allowSwipe = Boolean(card.allowSwipe)
        if (typeof thresholdSlider !== "undefined" && thresholdSlider && !thresholdSlider.pressed) {
            swipeThreshold = Number(card.swipeThreshold)
            thresholdSlider.value = swipeThreshold
        }
        if (typeof deadzoneSlider !== "undefined" && deadzoneSlider && !deadzoneSlider.pressed) {
            touchDeadzone = Number(card.touchDeadzone)
            deadzoneSlider.value = touchDeadzone
        }
        folded = Boolean(card.folded)
        hidden = Boolean(card.hidden)
    }

    Component.onCompleted: syncFromController()
    onTargetCardIdChanged: syncFromController()

    Connections {
        target: ctrl
        function onCardsChanged() { page.syncFromController() }
        function onFoldChanged(cardId, isFolded) {
            if (cardId === page.targetCardId)
                page.folded = isFolded
        }
        function onCardBehaviorChanged(cardId, key, val) {
            if (cardId !== page.targetCardId)
                return
            if (key === "autoCollapse") {
                page.autoCollapse = Boolean(val)
            } else if (key === "allowSwipe") {
                page.allowSwipe = Boolean(val)
            } else if (key === "collapseDelay" && !delaySlider.pressed) {
                page.collapseDelay = Number(val)
                delaySlider.value = page.collapseDelay
            } else if (key === "swipeThreshold" && !thresholdSlider.pressed) {
                page.swipeThreshold = Number(val)
                thresholdSlider.value = page.swipeThreshold
            } else if (key === "touchDeadzone" && !deadzoneSlider.pressed) {
                page.touchDeadzone = Number(val)
                deadzoneSlider.value = page.touchDeadzone
            }
        }
    }

    title: page.hostWin ? page.hostWin.cardTitle(targetCardId) : (ctrl.strings["module." + targetCardId] || targetCardId)
    readonly property string cardSource: {
        const card = (page.hostWin && page.targetCardId) ? page.hostWin.findCardData(page.targetCardId) : null
        return (card && card.source) ? card.source : "official"
    }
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
                page.syncFromController()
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

    property bool moduleLoaderReady: false

    Timer {
        id: moduleLoaderDelay
        interval: 45
        repeat: false
        running: true
        onTriggered: page.moduleLoaderReady = true
    }

    // 页面离开栈时立即卸载模块设置子树，避免旧页面控件与离屏纹理滞留内存
    StackView.onRemoved: {
        moduleLoaderDelay.stop()
        page.moduleLoaderReady = false
        moduleSettingsLoader.active = false
        moduleSettingsLoader.source = ""
    }

    // 独立模块自提供的总控设置页片段（延迟 45ms 异步加载，确保侧栏高亮与标题切换瞬时响应）
    Loader {
        id: moduleSettingsLoader
        Layout.fillWidth: true
        asynchronous: true
        active: page.moduleLoaderReady && page.moduleSettingsUrl !== ""
        visible: status === Loader.Ready
        opacity: status === Loader.Ready ? 1.0 : 0.0
        source: page.moduleSettingsUrl

        Behavior on opacity { NumberAnimation { duration: 110; easing.type: Easing.OutCubic } }

        onLoaded: {
            if (item) {
                item.width = Qt.binding(function() { return moduleSettingsLoader.width })
                if ("bridge" in item)
                    item.bridge = Qt.binding(function() { return page.moduleSettingsBridge })
            }
        }
    }

    // 文字/标语过渡配置（仅在无独立子包挂载的纯内存演示模式下显示）
    Column {
        visible: page.targetCardId === "banner" && page.moduleSettingsUrl === ""
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.banner.contentSection"] || "Content & display"
            bottomPadding: 4
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_text_quote_20_regular"
            title: ctrl.strings["settings.banner.overflowTitle"] || "Overflow display mode"
            description: ctrl.strings["settings.banner.overflowDesc"] || ""

            ScrollComboBox {
                Layout.preferredWidth: 180
                model: [
                    ctrl.strings["settings.banner.overflow.wrap"] || "Auto wrap",
                    ctrl.strings["settings.banner.overflow.scroll"] || "Horizontal scroll"
                ]
                currentIndex: ctrl.bannerOverflowMode === "scroll" ? 1 : 0
                onActivated: (index) => ctrl.setBannerOverflowMode(index === 1 ? "scroll" : "wrap")
            }
        }
    }

    // 分组 1：显示与收起状态
    Column {
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.detail.stateSection"] || "State"
            bottomPadding: 4
        }

        SettingCard {
            width: parent.width
            icon.name: page.folded
                ? "ic_fluent_panel_right_expand_20_regular"
                : "ic_fluent_panel_right_20_regular"
            title: page.folded
                ? (ctrl.strings["drawer.foldedBadge"] || "Folded")
                : (ctrl.strings["drawer.fold"] || "Fold")
            description: (page.cardSource === "third_party" ? "data/plugins/" : "data/modules/") + page.targetCardId + "/config.json"

            Button {
                text: page.folded
                    ? (ctrl.strings["drawer.unfold"] || "Expand")
                    : (ctrl.strings["drawer.fold"] || "Fold")
                onClicked: {
                    const next = !page.folded
                    page.folded = next
                    ctrl.setFolded(page.targetCardId, next)
                }
            }
        }

        SettingCard {
            width: parent.width
            icon.name: page.hidden ? "ic_fluent_eye_off_20_regular" : "ic_fluent_eye_20_regular"
            title: page.hidden
                ? (ctrl.strings["drawer.hiddenBadge"] || "Hidden")
                : (ctrl.strings["drawer.hide"] || "Hide")
            description: "data/layout.json"

            Button {
                text: page.hidden
                    ? (ctrl.strings["drawer.show"] || "Show")
                    : (ctrl.strings["drawer.hide"] || "Hide")
                onClicked: {
                    const next = !page.hidden
                    page.hidden = next
                    ctrl.setHidden(page.targetCardId, next)
                }
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_document_edit_20_regular"
            title: ctrl.strings["settings.external.openModuleConfig"] || "Module config file"
            description: (page.cardSource === "third_party" ? "data/plugins/" : "data/modules/") + page.targetCardId + "/config.json"

            Button {
                icon.name: "ic_fluent_open_20_regular"
                text: ctrl.strings["settings.external.openInEditor"] || "Open in Editor"
                onClicked: ctrl.openConfigFile(page.targetCardId)
            }
        }
    }

    // 分组 2：自动收起与手势
    Column {
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.detail.behaviorSection"] || "Behavior"
            bottomPadding: 4
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_timer_20_regular"
            title: ctrl.strings["settings.drawers.autoCollapse"] || ""

            Switch {
                checked: page.autoCollapse
                checkedText: ""
                uncheckedText: ""
                onToggled: {
                    page.autoCollapse = checked
                    ctrl.setBehavior(page.targetCardId, "autoCollapse", checked)
                }
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_clock_20_regular"
            title: ctrl.strings["settings.drawers.delay"] || ""

            Slider {
                id: delaySlider
                Layout.preferredWidth: 190
                from: 200
                to: 3000
                stepSize: 100
                snapMode: Slider.SnapOnRelease

                function commitValue() {
                    const snapped = Math.max(200, Math.min(3000, Math.round(value / 100) * 100))
                    page.collapseDelay = snapped
                    ctrl.setBehavior(page.targetCardId, "collapseDelay", snapped)
                }

                onMoved: {
                    page.collapseDelay = Math.max(200, Math.min(3000, Math.round(value / 100) * 100))
                    if (!pressed)
                        commitValue()
                }
                onPressedChanged: {
                    if (!pressed)
                        commitValue()
                }
            }
            Text {
                Layout.preferredWidth: 56
                horizontalAlignment: Text.AlignRight
                typography: Typography.Caption
                color: Theme.currentTheme.colors.textSecondaryColor
                text: (page.collapseDelay / 1000).toFixed(1) + (ctrl.strings["unit.seconds"] || " s")
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_panel_right_20_regular"
            title: ctrl.strings["settings.drawers.allowSwipe"] || ""

            Switch {
                checked: page.allowSwipe
                checkedText: ""
                uncheckedText: ""
                onToggled: {
                    page.allowSwipe = checked
                    ctrl.setBehavior(page.targetCardId, "allowSwipe", checked)
                }
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_arrow_sort_20_regular"
            title: ctrl.strings["settings.drawers.threshold"] || ""

            Slider {
                id: thresholdSlider
                Layout.preferredWidth: 190
                from: 8
                to: 200
                stepSize: 4
                snapMode: Slider.SnapOnRelease

                function commitValue() {
                    const snapped = Math.max(8, Math.min(200, Math.round(value / 4) * 4))
                    page.swipeThreshold = snapped
                    ctrl.setBehavior(page.targetCardId, "swipeThreshold", snapped)
                }

                onMoved: {
                    page.swipeThreshold = Math.max(8, Math.min(200, Math.round(value / 4) * 4))
                    if (!pressed)
                        commitValue()
                }
                onPressedChanged: {
                    if (!pressed)
                        commitValue()
                }
            }
            Text {
                Layout.preferredWidth: 56
                horizontalAlignment: Text.AlignRight
                typography: Typography.Caption
                color: Theme.currentTheme.colors.textSecondaryColor
                text: page.swipeThreshold + " px"
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_content_view_20_regular"
            title: ctrl.strings["settings.drawers.deadzone"] || ""

            Slider {
                id: deadzoneSlider
                Layout.preferredWidth: 190
                from: 0
                to: 64
                stepSize: 4
                snapMode: Slider.SnapOnRelease

                function commitValue() {
                    const snapped = Math.max(0, Math.min(64, Math.round(value / 4) * 4))
                    page.touchDeadzone = snapped
                    ctrl.setBehavior(page.targetCardId, "touchDeadzone", snapped)
                }

                onMoved: {
                    page.touchDeadzone = Math.max(0, Math.min(64, Math.round(value / 4) * 4))
                    if (!pressed)
                        commitValue()
                }
                onPressedChanged: {
                    if (!pressed)
                        commitValue()
                }
            }
            Text {
                Layout.preferredWidth: 56
                horizontalAlignment: Text.AlignRight
                typography: Typography.Caption
                color: Theme.currentTheme.colors.textSecondaryColor
                text: page.touchDeadzone + " px"
            }
        }
    }
}
