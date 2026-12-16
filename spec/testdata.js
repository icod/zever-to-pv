// Sanitized copy of the user's home.cgi fixture. Identifiers are synthetic.
export const registryId = "001122334455"
export const registryKey = "TESTKEYONLY0000"
export const hardwareVersion = "M11"
export const softwareVersion = "18625-797R+17829-719R"
export const time = "16:22"
export const date = "20/02/2022"
export const serialNumber = "ZS00000000000000"

export const content = `1
1
${registryId}
${registryKey}
${hardwareVersion}
${softwareVersion}
${time} ${date}
1
1
${serialNumber}
45
8.9
OK
Error`

export const testValues = {
  registryId,
  registryKey,
  hardwareVersion,
  softwareVersion,
  time,
  date,
  pacWatt: 45,
  energyTodayKWhRaw: 8.9,
  energyTodayKWhCorrected: 8.09,
  serialNumber,
}
