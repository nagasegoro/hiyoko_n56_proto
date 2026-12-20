-- 【開発用。fxmanifest.lua から読み込んでいない】使うとき: fxmanifest.lua に、client_script 'dev/diag.lua' と server_script 'dev/server.lua' を足す。
-- Debug tools (NOT loaded in the release): add `client_script 'dev/diag.lua'` and `server_script 'dev/server.lua'` to fxmanifest.lua to use them.
--
-- Hiyoko N56 Proto 診断(開発用)。1 輪のバイクが、ゲームの物理で、倒れずに走れるかを、自動で測る。
--   リソース開始(ensure / restart)のとき、接続中のプレイヤーの前に、バイクを出し、AI の運転手を乗せて、
--   ① 止まった状態(4 秒)② まっすぐ走る(10 秒)③ ブレーキ(3 秒)の傾きと速度を、サーバーのログ(`[hiyoko_n56_proto diag]`)に送る。
--   ハンドリングの値(重心・駆動力など)を変えた「変種」を、続けて試す(VARIANTS)。最後に、ふつうの値のバイクを 1 台、残す(乗れる)。
--   `/hiyoko_test [変種の名前]` = もう一度 / `/hiyoko_spawn` = バイクを 1 台出す / `/hiyoko_watch [秒]` = 自分が乗って走る間、傾きと速度を記録。
-- 配布するときは DEBUG を false にする(あるいは、このファイルを読み込まない)。
local DEBUG = true
if not DEBUG then return end

local AUTORUN = false   -- 試験は /hiyoko_test で手動(2026-12-20)
local _AUTORUN_OLD = false   -- 2026-12-20: 前のめりはギミックとして残す(ユーザー決定)ので、自動の試験は止めた。/hiyoko_test で手動
local MODEL = `hiyoko_n56_proto`
local DRIVER = `a_m_y_hipster_01`

-- 試す変種: { 名前, 変える値 = { { クラス, 項目, 種類('f' = 小数 / 'v' = ベクトル), 値 }, ... } }
local VARIANTS = {   -- 2026-12-20: 走ると揺れる・しばらく走ると飛ぶ → 安定する値を探す
    { 'base' },
    { 'inertia2', { { 'CHandlingData', 'vecInertiaMultiplier', 'v', { 2.0, 2.0, 2.0 } } } },
    { 'com-low', { { 'CHandlingData', 'vecCentreOfMassOffset', 'v', { 0.0, -0.10, -0.35 } } } },
    { 'damp-hi', { { 'CHandlingData', 'fSuspensionCompDamp', 'f', 10.0 }, { 'CHandlingData', 'fSuspensionReboundDamp', 'f', 18.0 } } },
    { 'susp-stiff', { { 'CHandlingData', 'fSuspensionForce', 'f', 12.0 } } },
}

local function send(msg)
    print('[hiyoko_n56_proto diag] ' .. msg)
    TriggerServerEvent('hiyoko_n56_proto:diag', msg)
end

local function round(v, n)
    local m = 10 ^ (n or 2)
    return math.floor(v * m + 0.5) / m
end

local function loadModel(hash)
    RequestModel(hash)
    local t = GetGameTimer() + 8000
    while not HasModelLoaded(hash) and GetGameTimer() < t do Wait(50) end
    return HasModelLoaded(hash)
end

local function groundAt(x, y, z)
    local ok, gz = GetGroundZFor_3dCoord(x, y, z + 3.0, false)
    return ok and gz or z
end

local function applySet(veh, set, restore)
    for _, s in ipairs(set or {}) do
        local cls, field, kind, value = s[1], s[2], s[3], s[4]
        if kind == 'f' then
            restore[#restore + 1] = { cls, field, kind, GetVehicleHandlingFloat(veh, cls, field) }
            SetVehicleHandlingFloat(veh, cls, field, value + 0.0)
        else
            local old = GetVehicleHandlingVector(veh, cls, field)
            restore[#restore + 1] = { cls, field, kind, { old.x, old.y, old.z } }
            SetVehicleHandlingVector(veh, cls, field, vector3(value[1] + 0.0, value[2] + 0.0, value[3] + 0.0))
        end
    end
end

local function applyRestore(veh, restore)
    for _, s in ipairs(restore) do
        local cls, field, kind, value = s[1], s[2], s[3], s[4]
        if kind == 'f' then
            SetVehicleHandlingFloat(veh, cls, field, value + 0.0)
        else
            SetVehicleHandlingVector(veh, cls, field, vector3(value[1] + 0.0, value[2] + 0.0, value[3] + 0.0))
        end
    end
end

local BONES = { 'chassis', 'wheel_lf', 'wheel_lr', 'forks_u', 'handlebars', 'hbgrip_l', 'hbgrip_r', 'seat_f', 'swingarm', 'headlight_l', 'taillight_l', 'windscreen' }

local function info(veh)
    send(('model: inCdimage=%s isBike=%s seats=%s wheels=%s class=%s type=%s'):format(tostring(IsModelInCdimage(MODEL)), tostring(IsThisModelABike(MODEL)),
        GetVehicleModelNumberOfSeats(MODEL), GetVehicleNumberOfWheels(veh), GetVehicleClass(veh), GetVehicleType and GetVehicleType(veh) or '?'))
    for _, name in ipairs(BONES) do
        local idx = GetEntityBoneIndexByName(veh, name)
        if idx ~= -1 then
            local p = GetOffsetFromEntityGivenWorldCoords(veh, GetWorldPositionOfEntityBone(veh, idx))
            send(('bone %-12s idx=%-3s offset=(%s, %s, %s)'):format(name, idx, round(p.x), round(p.y), round(p.z)))
        else
            send(('bone %-12s 見つからない'):format(name))
        end
    end
    for i = 0, GetVehicleNumberOfWheels(veh) - 1 do
        send(('wheel %s: xOffset=%s size=%s width=%s'):format(i, round(GetVehicleWheelXOffset(veh, i)), round(GetVehicleWheelSize(veh)), round(GetVehicleWheelWidth(veh))))
    end
    local com = GetVehicleHandlingVector(veh, 'CHandlingData', 'vecCentreOfMassOffset')
    send(('handling: mass=%s driveForce=%s maxFlatVel=%s com=(%s, %s, %s)'):format(GetVehicleHandlingFloat(veh, 'CHandlingData', 'fMass'),
        GetVehicleHandlingFloat(veh, 'CHandlingData', 'fInitialDriveForce'), GetVehicleHandlingFloat(veh, 'CHandlingData', 'fInitialDriveMaxFlatVel'),
        round(com.x), round(com.y), round(com.z)))
end

local function spawnBike()
    local ped = PlayerPedId()
    local fwd = GetEntityForwardVector(ped)
    local base = GetEntityCoords(ped)
    local sx, sy = base.x + fwd.x * 7.0, base.y + fwd.y * 7.0
    local z = groundAt(sx, sy, base.z)
    if not loadModel(MODEL) then
        send('モデルが読み込めない(model not loaded)')
        return nil
    end
    local heading = GetEntityHeading(ped)
    local veh = CreateVehicle(MODEL, sx, sy, z + 0.4, heading, true, false)
    SetModelAsNoLongerNeeded(MODEL)
    if not veh or veh == 0 then
        send('CreateVehicle が失敗')
        return nil
    end
    SetVehicleOnGroundProperly(veh)
    SetVehicleEngineOn(veh, true, true, false)
    return veh, vector3(sx + fwd.x * 90.0, sy + fwd.y * 90.0, z)
end

local function runVariant(v)
    local name, set = v[1], v[2]
    local veh, target = spawnBike()
    if not veh then return nil end
    local restore = {}
    applySet(veh, set, restore)
    send(('==== 変種 %s ===='):format(name))
    Wait(500)
    info(veh)

    if not loadModel(DRIVER) then send('運転手のモデルが読み込めない') DeleteEntity(veh) return nil end
    local pos = GetEntityCoords(veh)
    local drv = CreatePed(26, DRIVER, pos.x, pos.y, pos.z + 1.0, GetEntityHeading(veh), true, false)
    SetModelAsNoLongerNeeded(DRIVER)
    SetBlockingOfNonTemporaryEvents(drv, true)
    SetPedIntoVehicle(drv, veh, -1)
    Wait(600)

    local res = { name = name, maxPitch = 0.0, maxRoll = 0.0, top = 0.0, fell = false, idlePitch = nil, idleRoll = nil, out = false, dP = 0.0, dR = 0.0, n = 0, air = 0, maxH = 0.0 }
    local lastP, lastR, baseH = nil, nil, nil
    local function sample(stage, quiet)
        if not DoesEntityExist(veh) then res.fell = true return end
        local pitch, roll = GetEntityPitch(veh), GetEntityRoll(veh)
        local sp = GetEntitySpeed(veh) * 3.6
        res.maxPitch = math.max(res.maxPitch, math.abs(pitch))
        res.maxRoll = math.max(res.maxRoll, math.abs(roll))
        res.top = math.max(res.top, sp)
        local inVeh = IsPedInVehicle(drv, veh, false)
        if not inVeh then res.out = true end
        if IsEntityUpsidedown(veh) or math.abs(roll) > 70.0 or math.abs(pitch) > 70.0 then res.fell = true end
        local h = GetEntityHeightAboveGround(veh)
        if stage == 'idle' then baseH = h end
        if stage == 'drive' and sp > 20.0 then                -- 揺れ = 0.25 秒ごとの傾きの変化の平均・飛んだ = 止まった時より 30 cm 以上高い
            if lastP then res.dP = res.dP + math.abs(pitch - lastP); res.dR = res.dR + math.abs(roll - lastR); res.n = res.n + 1 end
            if baseH and h - baseH > 0.30 then res.air = res.air + 1 end
            if baseH then res.maxH = math.max(res.maxH, h - baseH) end
        end
        lastP, lastR = pitch, roll
        if not quiet then
            send(('[%s] speed=%s km/h pitch=%s roll=%s steer=%s onAllWheels=%s riderIn=%s z=%s'):format(stage, round(sp, 1), round(pitch, 1), round(roll, 1),
                round(GetVehicleSteeringAngle(veh), 1), tostring(IsVehicleOnAllWheels(veh)), tostring(inVeh), round(GetEntityCoords(veh).z)))
        end
        return pitch, roll
    end

    for i = 1, 8 do                                         -- ① 止まった状態(4 秒)
        Wait(500)
        local p, r = sample('idle')
        if i == 8 then res.idlePitch, res.idleRoll = p, r end
    end
    TaskVehicleDriveWander(drv, veh, 28.0, 786603)                                    -- ② 30 秒走る(28 m/s = 約 100 km/h を目標に。道なりに)
    for k = 1, 120 do
        Wait(250)
        sample('drive', k % 4 ~= 0)
        if res.fell then break end
    end
    BringVehicleToHalt(veh, 3.0, 3000, false)                                           -- ③ ブレーキ
    for _ = 1, 12 do
        Wait(250)
        sample('brake')
    end

    send(('RESULT %-10s fell=%s riderOut=%s maxPitch=%s maxRoll=%s top=%s km/h idlePitch=%s wobbleP=%s wobbleR=%s airSamples=%s maxRise=%s'):format(name, tostring(res.fell), tostring(res.out),
        round(res.maxPitch, 1), round(res.maxRoll, 1), round(res.top, 1), res.idlePitch and round(res.idlePitch, 1) or '-',
        res.n > 0 and round(res.dP / res.n, 2) or '-', res.n > 0 and round(res.dR / res.n, 2) or '-', res.air, round(res.maxH, 2)))
    applyRestore(veh, restore)
    DeleteEntity(drv)
    DeleteEntity(veh)
    return res
end

local running = false

local function runAll(only)
    if running then return end
    running = true
    send('==== 診断を開始(Hiyoko N56 Proto) ====')
    for _, v in ipairs(VARIANTS) do
        if not only or only == v[1] then
            local ok, err = pcall(runVariant, v)
            if not ok then send('エラー: ' .. tostring(err)) end
            Wait(1500)
        end
    end
    local veh = spawnBike()                                  -- 最後に、ふつうの値のバイクを 1 台、残す(乗れる)
    if veh then send('試験おわり。ふつうの値のバイクを 1 台、前に出した(乗れる)') end
    running = false
end

RegisterCommand('hiyoko_test', function(_, args) CreateThread(function() runAll(args[1]) end) end, false)
RegisterCommand('hiyoko_spawn', function() CreateThread(function() local v = spawnBike() if v then send('出した: ' .. v) end end) end, false)
RegisterCommand('hiyoko_watch', function(_, args)
    local secs = tonumber(args[1]) or 60
    CreateThread(function()
        send(('==== 乗って走る間の記録(%s 秒) ===='):format(secs))
        local t = GetGameTimer() + secs * 1000
        while GetGameTimer() < t do
            local veh = GetVehiclePedIsIn(PlayerPedId(), false)
            if veh ~= 0 and GetEntityModel(veh) == MODEL then
                send(('[watch] speed=%s km/h pitch=%s roll=%s steer=%s onAllWheels=%s z=%s'):format(round(GetEntitySpeed(veh) * 3.6, 1), round(GetEntityPitch(veh), 1),
                    round(GetEntityRoll(veh), 1), round(GetVehicleSteeringAngle(veh), 1), tostring(IsVehicleOnAllWheels(veh)), round(GetEntityCoords(veh).z)))
            end
            Wait(500)
        end
    end)
end, false)

if AUTORUN then
    CreateThread(function()
        Wait(6000)
        while not NetworkIsSessionStarted() or LocalPlayer.state.isLoggedIn == false or not IsScreenFadedIn() do Wait(1000) end
        Wait(2000)
        local c = GetEntityCoords(PlayerPedId())
        if #(c - vector3(0.0, 0.0, 0.0)) < 5.0 then return end
        runAll()
    end)
end
