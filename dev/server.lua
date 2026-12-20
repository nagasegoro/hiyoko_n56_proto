-- Debug only (see dev/diag.lua). / 開発用(dev/diag.lua を参照)。
-- Hiyoko N56 Proto(サーバー側)。dev/diag.lua(開発用の診断)の結果を、サーバーのログに出す。
RegisterNetEvent('hiyoko_n56_proto:diag', function(msg)
    print(('[hiyoko_n56_proto diag] [%s] %s'):format(source, tostring(msg):sub(1, 300)))
end)
