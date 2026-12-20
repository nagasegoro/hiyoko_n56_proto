-- Optional (Qbox): add this entry to qbx_core/shared/vehicles.lua, inside the returned table.
-- It removes the harmless server warning "No vehicle type found for model: hiyoko_n56_proto" when the bike is
-- spawned with /car, and lets shops / garages know the bike. Change `price` and `category` as you like.
-- 任意(Qbox): qbx_core/shared/vehicles.lua の、返している table の中に足します。
-- /car hiyoko_n56_proto のときの、サーバーの警告(害はない)が出なくなり、ショップ・ガレージが、このバイクを知ることができます。

    hiyoko_n56_proto = {
        name = 'Hiyoko N56 Proto',
        brand = 'N.GORO',
        model = 'hiyoko_n56_proto',
        price = 9000,
        category = 'motorcycles',
        type = 'bike',
        hash = `hiyoko_n56_proto`,
    },
