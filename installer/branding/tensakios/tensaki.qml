import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Controls.Material

Rectangle {
    id: root
    color: "#111111"
    Material.theme: Material.Dark
    Material.accent: "#efefef"
    property var catalog: ({screens:[],targets:({}),gpus:[],disks:"",zones:[],apps:[],keymap:[],kernel:[],performance:[],fs:[],locale:[],reserved:[]})
    property bool inspectFailed: false
    property bool scanning: false
    property string errorDetail: ""
    // Network is page two. Existing pages keep their identifiers.
    property int step: config.page===1?11:(config.page>1?config.page-1:0)
    property string diskMode: ["blank","manual","erase"][mode.currentIndex]||"blank"
    property bool mounted: false
    property bool planning: false
    property string planError: ""
    property string planSelection: ""
    property string consentPlan: ""
    property string block: ""
    property bool prepared: false
    property string usbWarning: t("Не извлекайте загрузочную флешку до окончания установки и выключения Live.", "Keep the USB drive connected until installation is complete and the Live session has shut down.", "Орнату аяқталып, Live жүйесі өшкенше USB дискісін шығармаңыз.")
    property var points: []
    property var network: points[wifi.currentIndex]||({})
    property string wifiStatus: ""
    property string logPath: ""
    property bool working: false
    function action(name,data) {
        working=true
        prepared=false
        wifiStatus=name==="prepare"?t("Сверяем время, зеркала и подписи…","Checking clock, mirrors and signatures…","Уақыт, айналар мен қолтаңбалар тексерілуде…"):"…"
        validate()
        config.utility(name,data)
    }
    function received(name,result,ok) {
        if(name==="logs" || name==="view"){logPath=result;return}
        if(name==="prepare"){
            working=false
            prepared=ok && result==="OK"
            wifiStatus=prepared?t("Подключено. Репозитории и ключи проверены.","Connected. Repositories and keys verified.","Қосылды. Репозиторийлер мен кілттер тексерілді."):result
            validate()
            return
        }
        working=false
        if(!ok){wifiStatus=t("Ошибка сети. ","Network error. ","Желі қатесі. ")+result;return}
        try {
            let reply=JSON.parse(result)
            if(name==="scan") {
                points=reply.points
                wifi.currentIndex=points.length?0:-1
                wifiStatus=points.length?t("Выберите сеть","Select a network","Желіні таңдаңыз"):t("Сети не найдены. Проверьте выключатель Wi-Fi и rfkill.","No networks found. Check Wi-Fi and rfkill.","Wi-Fi қосқышын тексеріңіз.")
            } else {
                if(reply.online){action("prepare",{});return}
                wifiStatus=reply.state+" · "+(reply.online?t("Зеркало Arch Linux доступно","Arch Linux mirror reachable","Arch Linux айнасы қолжетімді"):t("Нет доступа к зеркалу. Проверьте дату, DNS и сеть.","Mirror unavailable. Check clock, DNS and connection.","Уақытты, DNS және желіні тексеріңіз."))
            }
        } catch(err) {wifiStatus=t("Ошибка NetworkManager","NetworkManager error","NetworkManager қатесі")}
    }
    property int lang: 1
    property int edition: 0
    property url screenshotBase: "file:///usr/share/tensakios/screens/"
    property var extras: []
    property string preview: ""
    property var names: ["Hyprland (Pure)","Hyprland + Caelestia","GNOME (Pure)","KDE Plasma","GNOME + M3E"]
    property var ids: ["hyprland","caelestia","gnome","plasma","m3e"]
    property var desktops: ["hyprland"]
    property string primary: "hyprland"
    property var kernels: ["linux"]
    property string loginChoice: ""
    readonly property var logins: {
        const choices=[]
        if (desktops.includes("gnome") || desktops.includes("m3e")) choices.push("gdm")
        if (desktops.includes("plasma") || (!choices.length && desktops.length>1)) choices.push("sddm")
        return choices.length ? choices : ["greetd"]
    }
    readonly property string login: logins.includes(loginChoice) ? loginChoice :
        (primary==="plasma" ? "sddm" : logins[0])
    function chooseDesktop(id,enabled) {
        desktops=ids.filter(k=>k===id ? enabled : desktops.includes(k))
        if(!desktops.includes(primary)) primary=desktops[0]||""
        if(!logins.includes(loginChoice)) loginChoice=""
        edition=Math.max(0,ids.indexOf(enabled?id:primary))
        validate()
    }
    function choosePrimary(id) {
        if(!desktops.includes(id)) return
        primary=id
        edition=ids.indexOf(id)
        validate()
    }
    function t(ru,en,kk) { return [ru,en,kk][lang] }
    property var titles: [
        t("Язык и часовой пояс","Language and time zone","Тіл және уақыт белдеуі"),
        t("Клавиатура","Keyboard","Пернетақта"),
        t("Рабочее окружение","Desktop","Жұмыс ортасы"),
        t("Тема","Theme","Тақырып"),
        "lowercase UI",
        t("Приложения","Applications","Қолданбалар"),
        t("Ядро и графика","Kernel and graphics","Ядро және графика"),
        t("Производительность","Performance","Өнімділік"),
        t("Диски","Storage","Дискілер"),
        t("Пользователь","User","Пайдаланушы"),
        t("Проверка операций","Review operations","Әрекеттерді тексеру"),
        t("Сеть и Wi-Fi","Internet and Wi-Fi","Желі және Wi-Fi")
    ]
    function requestData() {
        return {profiles:primary,desktops:desktops,login:login,zone:zone.currentText,locale:catalog.locale[lang],keymap:keyboard.currentText,
            theme:light.checked?"light":"dark",lowercase:lower.checked,apps:extras,kernel:kernels,
            nvidia:gpu.checked,performance:root.catalog.performance[profile.currentIndex],fs:fs.currentText,storage:diskMode,target:device.currentText,user:user.text,autologin:autoLogin.checked}
    }
    function validate() {
        if (!mounted) return
        const r=requestData()
        let why=""
        if(scanning || inspectFailed || !catalog.zones.length) why=t("Проверьте список дисков.","Check the drive list.","Диск тізімін тексеріңіз.")
        else if(step===11 && !prepared) why=t("Подключитесь к сети и проверьте интернет.","Connect and check internet access.","Интернет байланысын тексеріңіз.")
        else if(step===2 && !desktops.includes(primary)) why=t("Отметьте хотя бы одно окружение.","Select at least one desktop.","Кемінде бір жұмыс ортасын таңдаңыз.")
        else if(step===6 && !kernels.length) why=t("Отметьте хотя бы одно ядро.","Select at least one kernel.","Кемінде бір ядро таңдаңыз.")
        else if(step===8 && !r.target) why=t("Выберите доступный диск или раздел.","Select an available disk or partition.","Қолжетімді диск немесе бөлімді таңдаңыз.")
        else if(step===9){
            if(!/^[a-z][a-z0-9_]{0,30}$/.test(r.user) || catalog.reserved.includes(r.user))
                why=t("Выберите свободное имя пользователя.","Choose an available username.","Бос пайдаланушы атын таңдаңыз.")
            else if(Array.from(password.text).length<4 || /[:\n\r\u0000]/.test(password.text) || encodeURIComponent(password.text).replace(/%[0-9A-F]{2}/g,"x").length>=512)
                why=t("Нужно от 4 символов без двоеточия, до 511 байт.","Use at least 4 characters without a colon, up to 511 bytes.","Қос нүктесіз кемінде 4 таңба, 511 байтқа дейін.")
            else if(password.text!==repeatPassword.text) why=t("Пароли не совпадают.","Passwords do not match.","Құпиясөздер сәйкес емес.")
        } else if(step===10) {
            if(planning) why=t("Проверяем диск…","Checking drive…","Диск тексерілуде…")
            else if(planError || !preview || !r.target || planSelection!==JSON.stringify(r)) why=planError || t("Повторите проверку диска.","Recheck this disk.","Дискіні қайта тексеріңіз.")
            else if(!approve.checked || consentPlan!==preview) why=t("Для продолжения отметьте галочку подтверждения.","Tick the confirmation box to continue.","Жалғастыру үшін растау жолағын белгілеңіз.")
            else {
                // Bind consent to the reviewed, immutable plan. Never ask the user to type a path.
                r.plan=consentPlan
                r.password=password.text
                r.confirm=r.target
                r.erase=true
                r.loss=true
            }
        }
        block=why
        config.setReady(why==="",r)
    }
    function clearPlan() {
        consentPlan=""
        approve.checked=false
        preview=""
        planError=""
        planSelection=""
        planning=false
    }
    function getPlan() {
        clearPlan()
        const r=requestData()
        planning=true
        planSelection=JSON.stringify(r)
        validate()
        config.requestPlan(r)
    }
    function acceptPlan(text,error) {
        if(step!==10 || !planning) return
        planning=false
        planError=error
        preview=error?"":text
        validate()
    }
    function refreshInventory() {
        if (scanning) return
        scanning=true
        inspectFailed=false
        errorDetail=""
        config.setReady(false,{})
        config.inspect()
    }
    Connections {
        target: config
        function onPlanReady(text,error) {root.acceptPlan(text,error)}
        function onUtilityResult(name,result,ok) {root.received(name,result,ok)}
        function onInventoryReady(json, error) { root.receiveInventory(json, error) }
    }
    function receiveInventory(json, detail) {
        scanning=false
        inspectFailed=true
        errorDetail=detail
        try {
            const data=JSON.parse(json)
            if(!data.zones.length) return
            if(catalog.zones.length){
                catalog.targets=data.targets
                catalog.disks=data.disks
                catalog=Object.assign({},catalog)
                inspectFailed=false
                Qt.callLater(validate)
                return
            }
            catalog=data
            lang=config.language==="ru"?0:config.language==="kk"?2:1
            zone.currentIndex=Math.max(0,catalog.zones.indexOf(lang===0?"Europe/Moscow":lang===2?"Asia/Almaty":"UTC"))
            profile.currentIndex=1
            if(!data.targets.blank.length && data.targets.manual.length) mode.currentIndex=1
            inspectFailed=false
        } catch(error) { console.warn("tensakiOS inventory unavailable") }
        Qt.callLater(validate)
    }
    Component.onCompleted: {mounted=true;Qt.callLater(onActivate)}
    function onActivate() {
        if(!catalog.zones.length) refreshInventory()
        if(step===10 && !planning) getPlan()
        Qt.callLater(validate)
    }
    function onLeave() {}
    onStepChanged: {
        if(!mounted) return
        config.setReady(false,{})
        clearPlan()
        Qt.callLater(refreshStep)
    }
    function refreshStep(){
        if(scroller.contentItem instanceof Flickable) scroller.contentItem.contentY=0
        if(step===11 && !working)action("status",{})
        if(step===10 && !planning) getPlan()
        validate()
    }
    component Copy: Label {
        Layout.fillWidth:true
        wrapMode:Text.WordWrap
        font.pixelSize:16
        color:"#dfdfdf"
        textFormat:Text.PlainText
    }
    component Select: ComboBox {
        Layout.fillWidth:true
        font.pixelSize:16
    }
    ScrollView {
        id:scroller
        anchors.fill:parent
        anchors.margins:root.width<650?10:18
        contentWidth:availableWidth
        ColumnLayout {
            width:scroller.availableWidth
            spacing:6
            RowLayout {
                Layout.fillWidth:true
                Image {source:"logo.png";sourceSize.width:170;Layout.preferredWidth:root.width<650?100:144;Layout.preferredHeight:36;fillMode:Image.PreserveAspectFit}
                Item {Layout.fillWidth:true}
                Button {text:root.t("Терминал","Terminal","Терминал");onClicked:config.terminal(false)}
                Button {text:root.t("Журнал","Log","Журнал");onClicked:config.utility("view",{})}
                Button {text:root.t("Сохранить лог","Save log","Журнал");onClicked:config.utility("logs",{})}
                Label {text:(config.page+1)+" / 12";color:"#cccccc"}
            }
            Copy {visible:!!root.logPath;text:root.logPath;font.pixelSize:13}
            ProgressBar {from:0; to:12; value:config.page+1;Layout.fillWidth:true}
            RowLayout {
                LoadingMark {
                    id:mark
                    objectName:"loadingMark"
                    Layout.preferredWidth:36;Layout.preferredHeight:36
                    rest:["Circle","Cookie9Sided","SoftBurst","Cookie12Sided"][root.step%4]
                    running:root.working || root.planning || root.scanning
                    reducedMotion:profile.currentIndex===0
                }
                Label {Layout.fillWidth:true;font.pixelSize:root.width<650?23:28;font.bold:true;wrapMode:Text.WordWrap;text:root.titles[root.step]}
            }
            Copy {visible:root.step===0 || root.step===10; text:root.usbWarning; font.pixelSize:14}
            ColumnLayout {
                visible:root.step===0;Layout.fillWidth:true
                LoadingMark {reducedMotion:mark.reducedMotion;running:root.scanning;visible:running;Layout.alignment:Qt.AlignHCenter}
                Copy {visible:root.scanning;text:root.t("Проверяем диски и часовые пояса…","Reading drives and time zones…","Дискілер мен уақыт белдеулері тексерілуде…")}
                Copy {visible:root.inspectFailed;text:root.t("Не удалось прочитать список дисков.","Cannot read the drive list.","Дискілер тізімі оқылмады.")+"\n"+root.errorDetail}
                Button {visible:root.inspectFailed;text:root.t("Повторить","Retry","Қайталау");onClicked:root.refreshInventory()}
                Select {model:["Русский","English","Қазақша"];currentIndex:root.lang;onActivated:root.lang=currentIndex}
                Select {id:zone;model:root.catalog.zones}
            }
            ColumnLayout {
                visible:root.step===11
                Layout.fillWidth:true
                Copy {text:root.t("Нужен интернет для пакетов Arch Linux. Подключите кабель или выберите сеть Wi-Fi.","Arch Linux packages require internet. Use Ethernet or connect to Wi-Fi.","Arch Linux пакеттері үшін интернет қажет. Кабель не Wi-Fi желісін пайдаланыңыз.")}
                RowLayout {
                    Button {text:root.t("Найти сети","Scan Wi-Fi","Желілерді іздеу");enabled:!root.working;onClicked:root.action("scan",{})}
                    Button {text:root.t("Проверить снова","Check again","Қайта тексеру");enabled:!root.working;onClicked:root.action("status",{})}
                    LoadingMark {reducedMotion:mark.reducedMotion;running:root.working;visible:running;Layout.preferredWidth:32;Layout.preferredHeight:32}
                }
                Select {id:wifi;model:root.points.map(p=>(p.active?"✓  ":"")+p.ssid+"   ·   "+p.level+"%   "+p.security);onActivated:secret.clear()}
                TextField {id:secret;Layout.fillWidth:true;visible:!!root.network.security;maximumLength:128;echoMode:TextInput.Password;placeholderText:root.t("Пароль Wi-Fi","Wi-Fi password","Wi-Fi құпиясөзі")}
                RowLayout {
                    Button {
                        text:root.t("Подключиться","Connect","Қосылу")
                        enabled:!root.working && !!root.network.ssid && (root.network.active || !root.network.security || secret.text.length>0)
                        onClicked:{
                            root.action("connect",{ssid:root.network.ssid,bssid:root.network.bssid,dev:root.network.dev,password:secret.text})
                            secret.clear()
                        }
                    }
                    Button {text:"NetworkManager · nmtui";onClicked:config.terminal(true)}
                }
                Copy {text:root.wifiStatus}
                Copy {font.pixelSize:13;text:root.t("Подключение действует в Live. Скрытые и корпоративные сети доступны через nmtui.","Live session only. Use nmtui for hidden or enterprise networks.","Тек Live сеансы. Жасырын желілер үшін nmtui пайдаланыңыз.")}
            }
            ColumnLayout {
                visible:root.step===1;Layout.fillWidth:true
                Select {id:keyboard;model:root.catalog.keymap}
                Copy {text:root.t("Чувствительность тачпада в Live","Live touchpad sensitivity","Live сенсорлық тақтасы")+"   "+Math.round(touch.value*100)+"%"}
                Slider {id:touch;Layout.fillWidth:true;from:-1;to:1;value:0.45;stepSize:0.05;onPressedChanged:if(!pressed)config.sensitivity(value)}
                Button {text:root.t("Применить","Apply","Қолдану");onClicked:config.sensitivity(touch.value)}
                Copy {text:root.t("Раскладка для графического сеанса. Консоль остаётся US.","Graphical session layout. The console keeps US.","Графикалық сеанс жаймасы. Консольде US қалады.")}
            }
            ColumnLayout {
                visible:root.step===2;Layout.fillWidth:true
                Copy {font.pixelSize:14;text:root.t("Можно выбрать несколько окружений. Менять их можно при входе.","Select one or more desktops. Switch between them at login.","Бірнеше ортаны таңдауға болады. Кіру кезінде ауыстырыңыз.")}
                GridLayout {
                    Layout.fillWidth:true;columns:root.width>=490?2:1;rowSpacing:0
                    Repeater {
                        model:root.ids
                        CheckBox {
                            required property int index
                            required property string modelData
                            objectName:"desktop-"+modelData
                            Material.accent:light.checked?"#68539f":"#c6b3ff"
                            Layout.fillWidth:true
                            text:root.names[index]
                            checked:root.desktops.includes(modelData)
                            onToggled:root.chooseDesktop(modelData,checked)
                        }
                    }
                }
                GridLayout {
                    visible:root.desktops.length>1
                    Layout.fillWidth:true;columns:root.width>=520?2:1;columnSpacing:14;rowSpacing:0
                    ColumnLayout {
                        Layout.fillWidth:true;spacing:0
                        Copy {id:defaultLabel;font.pixelSize:14;text:root.t("Рабочий стол по умолчанию","Default desktop","Әдепкі жұмыс үстелі")}
                        Select {
                            objectName:"primaryDesktop"
                            Accessible.name:defaultLabel.text
                            model:root.desktops.map(k=>root.names[root.ids.indexOf(k)])
                            currentIndex:root.desktops.indexOf(root.primary)
                            onActivated:index=>root.choosePrimary(root.desktops[index])
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth:true;spacing:0
                        Copy {id:loginLabel;font.pixelSize:14;text:root.t("Экран входа","Login screen","Кіру экраны")}
                        Select {
                            objectName:"loginScreen"
                            Accessible.name:loginLabel.text
                            model:root.logins.map(k=>k==="gdm"?"GNOME · GDM":k==="sddm"?(root.desktops.includes("plasma")?"KDE · SDDM":"SDDM"):"greetd")
                            currentIndex:root.logins.indexOf(root.login)
                            enabled:root.logins.length>1
                            onActivated:index=>{root.loginChoice=root.logins[index];root.validate()}
                        }
                    }
                }
                RowLayout {
                    visible:root.desktops.length>0
                    Layout.fillWidth:true;spacing:14
                    Image {
                        id:previewImage
                        objectName:"desktopScreenshot"
                        source:root.catalog.screens.includes(root.ids[root.edition])?root.screenshotBase.toString()+root.ids[root.edition]+".png":""
                        visible:status===Image.Ready
                        Layout.preferredWidth:Math.min(300,scroller.availableWidth*0.45)
                        Layout.preferredHeight:width*0.625
                        sourceSize.width:600
                        fillMode:Image.PreserveAspectFit
                    }
                    ColumnLayout {
                        Layout.fillWidth:true;spacing:4
                        Copy {font.bold:true;text:root.names[root.edition]}
                        Copy {font.pixelSize:14;text:[root.t("Тайлинг, Waybar и Fuzzel","Tiling, Waybar and Fuzzel","Тайлинг, Waybar және Fuzzel"),
                            root.t("Панель, виджеты и анимации Caelestia Shell","Caelestia Shell, widgets and animations","Caelestia Shell панелі, виджеттер және анимация"),
                            root.t("Обзор рабочих мест и приложения GTK","Overview and GTK apps","Жұмыс орындары және GTK қолданбалары"),
                            root.t("Виджеты Plasma и приложения Qt","Plasma widgets and Qt apps","Plasma виджеттері және Qt қолданбалары"),
                            root.t("Адаптивный док, панель и цвета обоев","Adaptive dock, panel and wallpaper colors","Бейімделетін док, панель және тұсқағаз түстері")][root.edition]}
                        Copy {
                            font.pixelSize:13;color:"#bfbfbf"
                            text:root.ids[root.edition]==="m3e" ? root.t("GNOME (Pure) доступен для восстановления","GNOME (Pure) is available for recovery","Қалпына келтіру үшін GNOME (Pure) қолжетімді") : root.t("Выбор можно изменить перед установкой","You can change your selection before installation","Орнатуға дейін таңдауды өзгертуге болады")
                        }
                    }
                }
            }
            ColumnLayout {
                visible:root.step===3;Layout.fillWidth:true
                Switch {id:light;objectName:"lightMode";text:root.t("Светлая тема","Light theme","Ашық тақырып")}
                Rectangle {Layout.fillWidth:true;Layout.preferredHeight:115;radius:28;color:light.checked?"#fafafa":"#000000"
                    Image {objectName:"themeWordmark";anchors.centerIn:parent;source:light.checked?"logo-black.png":"logo.png";width:210;height:60;fillMode:Image.PreserveAspectFit}}
            }
            ColumnLayout {
                visible:root.step===4;Layout.fillWidth:true
                Switch {id:lower;text:root.t("Строчные подписи","Lowercase labels","Кіші әріптер")}
                Copy {text:root.t("Меняет только поддерживаемые подписи интерфейса.","Changes supported interface labels only.","Тек қолдау көрсетілетін интерфейс жазулары өзгереді.")}
            }
            ColumnLayout {
                visible:root.step===5;Layout.fillWidth:true
                Repeater {
                    model:root.catalog.apps
                    CheckBox {
                        required property string modelData
                        required property int index
                        Layout.fillWidth:true
                        icon.name:["web-browser-symbolic","x-office-document-symbolic","media-playback-start-symbolic","image-x-generic-symbolic","mail-unread-symbolic","applications-graphics-symbolic"][index]
                        text:["Firefox","LibreOffice","VLC","GIMP","Thunderbird","Krita"][index]+"   ·   "+[root.t("Интернет","Web","Интернет"),root.t("Офис","Office","Кеңсе"),root.t("Видео","Video","Бейне"),root.t("Фотографии","Photos","Фотосуреттер"),root.t("Почта","Mail","Пошта"),root.t("Рисование","Drawing","Сурет салу")][index]
                        onToggled:root.extras=checked?root.extras.concat([modelData]):root.extras.filter(x=>x!==modelData)}
                }
            }
            ColumnLayout {
                visible:root.step===6;Layout.fillWidth:true
                Copy {font.pixelSize:14;text:root.t("Можно выбрать несколько ядер и переключаться между ними в GRUB.","Select one or more kernels. Choose which one to boot in GRUB.","Бірнеше ядроны таңдап, GRUB мәзірінде ауыстыра аласыз.")}
                Repeater {
                    model:root.catalog.kernel
                    CheckBox {
                        required property string modelData
                        objectName:"kernel-"+modelData
                        Material.accent:light.checked?"#68539f":"#c6b3ff"
                        Layout.fillWidth:true
                        checked:root.kernels.includes(modelData)
                        text:modelData+"   ·   "+({
                            "linux":root.t("Стандартное","Standard","Стандартты"),
                            "linux-lts":root.t("Долгая поддержка","Long-term support","Ұзақ мерзімді қолдау"),
                            "linux-zen":root.t("Для рабочего стола","Desktop tuning","Жұмыс үстеліне арналған")
                        })[modelData]
                        onToggled:{
                            root.kernels=root.catalog.kernel.filter(k=>k===modelData ? checked : root.kernels.includes(k))
                            root.validate()
                        }
                    }
                }
                Copy {text:root.catalog.gpus.join("\n") || root.t("Не удалось определить GPU","GPU not detected","GPU анықталмады")}
                Copy {text:"Intel / AMD · Mesa     |     NVIDIA · "+(root.catalog.nvidia?"NVIDIA Open DKMS":"Nouveau")}
                CheckBox {id:gpu;text:"NVIDIA Open DKMS";enabled:!!root.catalog.nvidia}
                Copy {text:root.t("Выбирайте NVIDIA Open только для совместимой видеокарты.","Only select NVIDIA Open for a compatible GPU.","NVIDIA Open тек үйлесімді бейнекарта үшін.")}
            }
            Select {id:profile;visible:root.step===7;model:root.catalog.performance.map(v=>v.charAt(0).toUpperCase()+v.slice(1))}
            ColumnLayout {
                visible:root.step===8;Layout.fillWidth:true
                Copy {text:(root.catalog.efi?"UEFI":"Legacy BIOS")+"   ·   "+root.t("От 24 ГиБ. USB и занятые диски защищены.","Minimum 24 GiB. USB and busy disks are protected.","Кемінде 24 ГиБ. USB және қолданыстағы дискілер қорғалған.")}
                Copy {text:root.catalog.disks||"—";font.pixelSize:13;font.family:"monospace"}
                RowLayout {
                    Select {id:mode;objectName:"storageMode";model:[root.t("Пустой диск","Empty disk","Бос диск"),root.t("Вручную · выбрать раздел","Manual · select partition","Қолмен · бөлімді таңдау"),root.t("Удалить все разделы","Erase entire drive","Барлық бөлімдерді жою")];onActivated:root.validate()}
                    Button {text:root.t("Обновить","Rescan","Қайта іздеу");enabled:!root.scanning;onClicked:root.refreshInventory()}
                }
                Copy {text:mode.currentIndex===2?root.t("Будут удалены ВСЕ разделы выбранного диска, включая Windows, EFI и LUKS.","ALL partitions on this disk will be deleted, including Windows, EFI and LUKS.","Windows, EFI және LUKS қоса, БАРЛЫҚ бөлімдер жойылады."):
                    mode.currentIndex===1?root.t("Первый раздел станет корневым и будет отформатирован. Второй — EFI, сохраняется. Для изменения границ используйте терминал заранее.","Format the first partition as root. Keep the second (EFI). Use the terminal beforehand to resize partitions.","Бірінші бөлім пішімделеді. Екінші EFI бөлімі сақталады."):
                    root.t("Создать GPT на диске без разметки.","Create GPT on an empty drive.","Бос дискіде GPT жасау.")}
                Select {id:device;objectName:"device";model:root.catalog.targets[root.diskMode]||[];onCurrentTextChanged:if(root.step===8)root.validate()}
                Select {id:fs;objectName:"filesystem";model:root.catalog.fs}
                Copy {visible:!device.currentText;text:root.t("Нет цели в этом режиме. Для существующей разметки выберите другой режим. Закройте смонтированные и расшифрованные тома.","No target in this mode. For existing partitions change mode. Unmount filesystems and close mapped volumes.","Басқа режимді таңдаңыз. Қолданыстағы томдарды ажыратыңыз.")}
                Copy {visible:!!root.errorDetail;text:root.errorDetail}
            }
            ColumnLayout {
                visible:root.step===9;Layout.fillWidth:true
                TextField {id:user;objectName:"user";Layout.fillWidth:true;maximumLength:31;placeholderText:root.t("Имя пользователя","Username","Пайдаланушы аты");onTextChanged:root.validate()}
                Copy {text:root.t("Начните с латинской буквы. Допустимы a–z, 0–9 и _. Двоеточие в пароле запрещено.","Start with a letter. Use a–z, 0–9 and _. Passwords cannot contain a colon.","Латын әрпінен бастаңыз. a–z, 0–9 және _ рұқсат етіледі. Құпиясөзге қос нүкте қоймаңыз.")}
                Copy {visible:root.catalog.reserved.includes(user.text);text:root.t("Системное имя занято.","This name is reserved.","Бұл атау бос емес.")}
                TextField {id:password;objectName:"password";Layout.fillWidth:true;placeholderText:root.t("Пароль, от 4 символов","Password, 4+ characters","Құпиясөз, кемі 4 таңба");echoMode:TextInput.Password;maximumLength:256;onTextChanged:root.validate()}
                TextField {id:repeatPassword;objectName:"repeatPassword";Layout.fillWidth:true;placeholderText:root.t("Повтор пароля","Repeat password","Құпиясөзді қайталаңыз");echoMode:TextInput.Password;maximumLength:256;onTextChanged:root.validate()}
                Copy {visible:password.text.length>0 && (password.text.length<10 || /^[0-9]+$/.test(password.text));color:"#ffc9ac";text:root.t("Короткий или цифровой пароль легко подобрать. Лучше использовать длинную фразу.","Short or numeric passwords are easy to guess. A long passphrase is safer.","Қысқа не тек сандық құпиясөз әлсіз. Ұзын тіркесті қолданыңыз.")}
                Switch {id:autoLogin;objectName:"autologin";text:root.t("Автовход без запроса пароля","Automatic desktop login","Құпиясөзсіз автоматты кіру")}
                Copy {visible:autoLogin.checked && root.desktops.length>1;font.pixelSize:14;text:root.t("Для смены окружения выйдите из сеанса. При включении откроется ","Log out to switch desktops. Startup opens ","Ортаны ауыстыру үшін сеанстан шығыңыз. Іске қосылғанда ашылады ")+root.names[root.ids.indexOf(root.primary)]}
                Copy {visible:autoLogin.checked;font.pixelSize:14;text:root.t("Любой сможет войти при включении компьютера. Для разблокировки экрана и управления системой нужен пароль.","Anyone can access the desktop at startup. Screen unlock and administration still require a password.","Компьютерді қосқанда кез келген адам кіре алады. Әкімшілік әрекеттерге құпиясөз қажет.")}
            }
            ColumnLayout {
                visible:root.step===10;Layout.fillWidth:true
                LoadingMark {reducedMotion:mark.reducedMotion;running:root.planning;visible:running;Layout.preferredHeight:32;Layout.preferredWidth:32}
                Copy {visible:!!root.preview;objectName:"plan";text:root.preview;font.pixelSize:14;wrapMode:Text.Wrap}
                Rectangle {
                    visible:!!root.preview && !root.planning && !root.planError
                    Layout.fillWidth:true;implicitHeight:approval.implicitHeight+20;radius:20;color:"#302a28"
                    ColumnLayout {
                        id:approval;anchors.left:parent.left;anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter;anchors.margins:12
                        Copy {text:(root.diskMode==="erase"?root.t("Все разделы и данные будут удалены","All partitions and data will be deleted","Барлық бөлімдер мен деректер жойылады"):root.t("Будет отформатирован раздел","Partition will be formatted","Бөлім пішімделеді"))+" · "+device.currentText.split(" + ")[0]+(root.preview.includes("LUKS")?root.t(" · данные LUKS будут потеряны"," · LUKS data will be lost"," · LUKS деректері жойылады"):"");color:"#ffcfb8";font.bold:true}
                        CheckBox {
                            id:approve;objectName:"approvePlan"
                            text:root.t("Подтверждаю удаление данных","I confirm data loss","Деректерді жоюды растаймын")
                            onCheckedChanged:{
                                if(!root.mounted) return
                                root.consentPlan=checked?root.preview:""
                                root.validate()
                            }
                        }
                    }
                }
                Button {visible:!!root.planError;text:root.t("Повторить","Retry","Қайталау");onClicked:root.getPlan()}
            }
            Copy {objectName:"blockedReason";visible:!!root.block;text:root.block;color:"#ffd6bc";font.pixelSize:14;wrapMode:Text.Wrap}
        }
    }
}
