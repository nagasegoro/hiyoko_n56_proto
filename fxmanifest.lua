fx_version 'cerulean'
game 'gta5'

name 'hiyoko_n56_proto'
author 'N.GORO & Claude'
description 'Hiyoko N56 Proto - a cute duck-shaped one-wheel motorbike. / アヒル型の 1 輪バイク。'
version '0.1.0'
license 'MIT (code) / CC BY 4.0 (3D model, created with Meshy)'

files {
    'data/vehicles.meta',
    'data/handling.meta',
    'data/carvariations.meta',
}

data_file 'HANDLING_FILE'          'data/handling.meta'
data_file 'VEHICLE_METADATA_FILE'  'data/vehicles.meta'
data_file 'VEHICLE_VARIATION_FILE' 'data/carvariations.meta'

client_script 'client.lua'
