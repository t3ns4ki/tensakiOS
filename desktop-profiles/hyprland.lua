-- Hyprland 0.57+ (Lua). Load settings written by tensaki Settings.
local state=(os.getenv("XDG_CONFIG_HOME") or os.getenv("HOME").."/.config").."/tensakios/hypr.lua"
local ok,p=pcall(dofile,state)
if not ok then p={profile="balanced",keymap="us",motion=true} end
local pure=p.edition~="caelestia"
local light=p.profile=="lightweight"
hl.monitor({output="",mode="preferred",position="auto",scale="auto"})
hl.config({
    general={gaps_in=p.gap or 4,gaps_out=p.margin or 8,border_size=p.border or 2,col={active_border="rgba(eeeeeeff)",inactive_border="rgba(404040ff)"}},
    decoration={rounding=p.corners or 16,shadow={enabled=p.shadow==true},blur={enabled=not light and p.blur~=false,size=4,passes=p.passes or 1}},
    animations={enabled=(not light and p.motion)},
    input={sensitivity=(p.speed or 0)/100,follow_mouse=p.focus==false and 0 or 1,
           touchpad={tap_to_click=p.tap~=false,natural_scroll=p.natural==true},
           kb_layout=p.keymap=="us" and "us" or ("us,"..p.keymap),kb_options="grp:alt_shift_toggle"},
    misc={disable_autoreload=true,disable_hyprland_logo=true,force_default_wallpaper=0}
})
if p.management~="tiling" then
    hl.window_rule({name="tensaki-floating",match={class=".+"},float=true})
end
hl.on("hyprland.start",function()
    local env=os.getenv("TENSAKIOS_HYPR_PROFILE") and " TENSAKIOS_HYPR_PROFILE" or ""
    -- Start the panel only after importing this session's compositor socket.
    local publish="dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP HYPRLAND_INSTANCE_SIGNATURE"..env
    if pure then
        hl.exec_cmd(publish.." && systemctl --user restart tensaki-waybar.service || waybar")
    else
        hl.exec_cmd(publish)
    end
    hl.exec_cmd("tensaki-session")
    hl.exec_cmd("nm-applet --indicator")
    hl.exec_cmd("/usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1")
    if pure then
        hl.exec_cmd("mako")
        hl.exec_cmd("hypridle")
        hl.exec_cmd("blueman-applet")
    else
        hl.exec_cmd("tensaki-caelestia")
    end
end)
local function run(keys,cmd) hl.bind(keys,hl.dsp.exec_cmd(cmd)) end
run("SUPER + Return","foot")
run("SUPER + E","thunar")
run("SUPER + comma","tensaki-settings")
run("SUPER + SHIFT + space","tensaki-start")
run("SUPER + space",pure and "fuzzel" or "caelestia shell drawers toggle launcher")
run("SUPER + L",pure and "hyprlock" or "caelestia shell lock lock")
run("SUPER + Escape",pure and "tensaki-power" or "caelestia shell drawers toggle session")
if not pure then
    run("SUPER + D","caelestia shell drawers toggle dashboard")
    run("SUPER + A","tensaki-shelf")
    run("SUPER + W","tensaki-shelf windows")
else
    run("SUPER + A","fuzzel")
end
run("SUPER + B","blueman-manager")
run("SUPER + N","nm-connection-editor")
run("SUPER + P","pavucontrol")
hl.bind("SUPER + S",hl.dsp.workspace.toggle_special("shelf"))
hl.bind("SUPER + SHIFT + S",hl.dsp.window.move({workspace="special:shelf"}))
for _,dir in ipairs({"left","right","up","down"}) do
    hl.bind("SUPER + "..dir,hl.dsp.focus({direction=dir}))
end
run("XF86AudioRaiseVolume","wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+")
run("XF86AudioLowerVolume","wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-")
run("XF86AudioMute","wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle")
run("XF86MonBrightnessUp","brightnessctl set 5%+")
run("XF86MonBrightnessDown","brightnessctl set 5%-")
hl.bind("SUPER + Q",hl.dsp.window.close())
hl.bind("SUPER + V",hl.dsp.window.float({action="toggle"}))
hl.bind("SUPER + mouse:272",hl.dsp.window.drag(),{mouse=true})
hl.bind("SUPER + mouse:273",hl.dsp.window.resize(),{mouse=true})
for i=1,10 do
    local key=tostring(i%10)
    hl.bind("SUPER + "..key,hl.dsp.focus({workspace=i}))
    hl.bind("SUPER + SHIFT + "..key,hl.dsp.window.move({workspace=i}))
end
