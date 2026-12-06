fx_version "cerulean"
game "gta5"
lua54 "yes"

shared_scripts {
    "@1nfx_lib/init.lua",
    "@1nfx_core/imports.lua",
    "config/config.lua",
}

client_scripts {
    "core/cl_main.lua",
    "core/cl_decoy.lua",
}

server_scripts {
    "@oxmysql/lib/MySQL.lua",
    "core/sv_main.lua",
    "core/sv_decoy.lua",
}

ui_page "html/index.html"

files {
    "html/index.html",
    "html/js/app.js",
}
