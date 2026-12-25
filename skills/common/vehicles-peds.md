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

## More Vehicle And Ped Traps

- The class is not only `CHandlingData`: `CCarHandlingData` and other sub-classes work when that car has the block. Without it F8 prints `No such field` and the value is 0.
- Gears run from 0 to 10 in `SetVehicleGearRatio`. Gear 0 is reverse and needs a negative ratio.
- Stopping a resource with a `HANDLING_FILE` leaves holes in the handling list, and `SetHandling...` can then raise an error for later names. Do not stop one with players online.
- Wheels 0 and 1 are the front ones with three or more wheels; with two wheels only 0 is.
- `GetVehicleSteeringAngle` is in degrees, `GetVehicleWheelSteeringAngle` is a raw value: never compare them.
- Built-in fuel use is `time step * RPM * fPetrolConsumptionRate * multiplier * 0.01`, and only for a running vehicle with a player at the wheel. The documentation leaves out the `0.01`.
- `OverrideReactionToVehicleSiren(state, reaction)` takes 0, 1 or 2 only. One wrong value blocks every later call until the player disconnects.
- `SetPedModelHealthConfig` changes the personality behind the model, which other models share: compare `GetPedModelPersonality` first. Only a disconnect undoes it.
- `AddHealthConfig` keeps the old values when the name exists, also after a restart. Set the values afterwards with the `SetHealthConfig...` natives; they do nothing for a built-in config that no ped has used yet.
- The collection name of the base game is `""`; `nil` raises an error. For props the check is `GetPedPropGlobalIndexFromCollection`.
- `SetPedTurningThresholds` belongs to the settings that reset for all resources when one of them stops.
- A wrong name in `GetGamePool` raises an error on the client. `CNetObject` holds no peds and no vehicles, and the order is not by distance.
