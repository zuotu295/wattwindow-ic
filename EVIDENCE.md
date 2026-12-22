# WattWindow V2 · Stable Studionet 61999

[0xCf64a2D34DBD437a2190dD2976a14b01FCBd9807](https://explorer-studio.genlayer.com/address/0xCf64a2D34DBD437a2190dD2976a14b01FCBd9807)

Source SHA-256 `c33a9efdcd88756619f2f1510e33fe60f1c7354f75a0edaa7c271e7861ed9873`

10 FINALIZED transactions · 7 successful executions · 3 expected errors. All returned MAJORITY_AGREE.

The direct SMARD weekly files and Energy-Charts agreed on all 24 UTC prices. A three-hour booking cost −4449 cents. Contention produced NO_SPACE, the evening ceiling produced OVER_BUDGET, a stale write and repeated release reverted. A new wallet acquired the released block at revision 2. The final schedule reached revision 3. With no disputed prices a recheck reverted.

## External evidence

- [Energy-Charts](https://api.energy-charts.info/price?bzn=DE-LU&start=2024-06-02T00:00Z&end=2024-06-02T23:00Z)
- [SMARD week 1](https://www.smard.de/app/chart_data/4169/DE/4169_DE_hour_1716760800000.json)
- [SMARD week 2](https://www.smard.de/app/chart_data/4169/DE/4169_DE_hour_1717365600000.json)

## Receipts

|Case|Signer|Call|Execution|
|---|---|---|---|
|[deploy](https://explorer-studio.genlayer.com/tx/0x7de124eaf43c82289d7c1b67539cf5adfe4eaa141e945760a775e3f41ce05552)|1|deploy|SUCCESS|
|[index](https://explorer-studio.genlayer.com/tx/0x4c3e7ce386f49edaf74e43cd9a107ece94dddf114e3f46b1a398316d11418e1b)|1|index_day|SUCCESS|
|[negative](https://explorer-studio.genlayer.com/tx/0x6a3d5b63ffba7eaf83844f17b68dda101dd2c6a7e637406a878794605e7f98cd)|1|book|SUCCESS|
|[contention](https://explorer-studio.genlayer.com/tx/0xa77fb3a72650189ea964ac253eebc1c451a6129c9af79aac7df02db88ed554b7)|2|book|SUCCESS|
|[expensive](https://explorer-studio.genlayer.com/tx/0x03487dce1fea739296474b0102acb2ba5670d5653194d82789fe10074e7f46f9)|3|book|SUCCESS|
|[stale](https://explorer-studio.genlayer.com/tx/0x2416311a992822fea266424ff5edcc3bd2d01819e11b7b459e39b2cd5a7d6d27)|4|book|ERROR · Schedule changed|
|[release](https://explorer-studio.genlayer.com/tx/0xbe11f85874c90d666ab697c581218a3760f983326a3e43fc7230589cc85001e2)|1|release|SUCCESS|
|[repeat](https://explorer-studio.genlayer.com/tx/0x5f38d61c5738f33b59544f80801dd55be69a2c9e68db8fe3fa6fffd1b348dd4d)|1|release|ERROR · No active reservation|
|[reuse](https://explorer-studio.genlayer.com/tx/0x7b7ce034465af98e8a3e31b0436fe0ca37c7ecf0bd930d25336e741e5151ed9a)|4|book|SUCCESS|
|[noDisputes](https://explorer-studio.genlayer.com/tx/0x2e368119071cc93f37dc3ecf67bcc5ab2dc1979e024de83eba4062104e5d0945)|2|recheck|ERROR · No disputed prices|

## Signing addresses

1. `0xad2B23458E7D5eE6f85df9FC7828F65C20d0FBA2`
2. `0xABeC171131496cb7fAa8e05eF3D6bF71A0612680`
3. `0x5D0Fcf857c69c4b92218c615939831f805AbD918`
4. `0x89D2b4f5bb33873096133484bC4B42aC909f5dBa`

Run `npm run verify` for [the signed scenario](evidence.json).

[V1 receipts](archive/EVIDENCE.md) are independent of these counts.
