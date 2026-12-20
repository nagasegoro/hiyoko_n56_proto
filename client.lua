-- 車の名前とメーカー名(名前の鍵は 11 文字まで)
AddTextEntry('HIYOKON56P', 'Hiyoko N56 Proto')
AddTextEntry('HIYOKOMAKE', 'N.GORO')

local MODEL = `hiyoko_n56_proto`
local MAX_KMH = 150.0          -- 最高速の上限(0 = 上限なし)
local REAR_WHEEL_MOD = 24      -- 後輪の改造(見えない後輪なので、付けさせない)

CreateThread(function()
    local capped = 0
    while true do
        local wait = 1000
        local veh = GetVehiclePedIsIn(PlayerPedId(), false)
        if veh ~= 0 and GetEntityModel(veh) == MODEL then
            wait = 250
            if GetVehicleMod(veh, REAR_WHEEL_MOD) ~= -1 then
                SetVehicleMod(veh, REAR_WHEEL_MOD, -1, false)
            end
            if capped ~= veh and MAX_KMH > 0 then
                SetVehicleMaxSpeed(veh, MAX_KMH / 3.6)
                capped = veh
            end
        else
            capped = 0
        end
        Wait(wait)
    end
end)
