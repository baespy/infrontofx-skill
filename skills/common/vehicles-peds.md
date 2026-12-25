# Vehicles, Peds, Weapons

Client natives that mislead or stay switched on. Facts read from the FiveM source; look a native up with `node scripts/natives.mjs <Name>`.

## Handling

- `SetVehicleHandlingFloat(vehicle, class, field, value)` changes one vehicle. `SetHandlingFloat(name, class, field, value)` changes only cars spawned later.
- Handling is per client and gone after stream-out. Keep the tuning in a server-written state bag, and apply it again when the vehicle appears.
- The **field** decides the type: a float field needs `360.0`, flags and counts an integer. `360` stores almost zero.
- Names are case-sensitive, from `handling.meta`. A wrong one prints `No such field` and returns 0.
- `nInitialDriveGears` alone does nothing on a spawned car: also `SetVehicleHighGear` and `SetVehicleGearRatio` for each gear.
- Do not mix a `HANDLING_FILE` that redefines a name with `SetHandling...` on it.

## Vehicle State

- Wheel index counts from 0 to `GetVehicleNumberOfWheels(vehicle) - 1`. A wrong index gives 0, which looks like a destroyed wheel.
- `SetVehicleFlag` changes the **model** for this client, and a restart does not undo it.
- `GetVehicleDashboard...` keeps the last car's values after getting out: check that the player sits in one.
- `SetVehicleFuelLevel` has no upper limit: cap it at `fPetrolTankVolume`.
- Cfx vehicle natives raise no error for a dead vehicle: `DoesEntityExist` first.

## Peds And Clothes

- Save clothes as collection plus local index (`GetPedCollectionNameFromDrawable`, `GetPedCollectionLocalIndexFromDrawable`, `SetPedCollectionComponentVariation`): global numbers move with a game update. The base game is `""`.
- An unknown collection or index does nothing, silently: check `GetPedDrawableGlobalIndexFromCollection(...) ~= -1`.
- `SetPedHeadBlendData` followed at once by some freemode masks can crash the client: apply in stages.
- An area blip (`AddBlipForArea`) ignores `SetBlipAsShortRange`: create and remove it by distance.

## Weapons

- `SetWeaponRecoilShakeAmplitude` and `SetWeaponAccuracySpread` change the weapon for every ped on this client. Read the old value first and write it back on stop.
- `0.0` from a damage modifier getter can mean unknown: handle it before multiplying.

## Undo In `onResourceStop`

These stay until the player disconnects: `SetWeaponsNoAimBlocking`, `SetFuelConsumptionState`, `SetFuelConsumptionRateMultiplier`, `SetGlobalPassengerMassMultiplier` (default 0.05), `SetVehicleXmasSnowFactor`, `SetFlyThroughWindscreenParams`, `SetFallDamageMultiplier`, `SetPedMeleeCombatLimits` (default 1, 3, 3).

`SetWeaponsNoAutoswap`, `SetWeaponsNoAutoreload`, `SetFlashLightKeepOnWhileMoving` and `SetAimCooldown` reset for **all** resources when one that used them stops: one owner each, called once, never per frame.

`GetGamePool` takes `CPed`, `CVehicle`, `CObject`, `CNetObject`, `CPickup`. Prefer it to `FindFirst...`, whose 64 handles are shared by all resources.
