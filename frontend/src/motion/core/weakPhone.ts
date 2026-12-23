const WEAK_CORES = 2;
const WEAK_MEMORY_GB = 2;

interface DeviceHints {
  connection?: { saveData?: boolean };
  deviceMemory?: number;
}

/** An unknown signal means a normal phone: Safari never reports memory and data saving. */
export function isWeakPhone(): boolean {
  const { connection, deviceMemory, hardwareConcurrency } = navigator as Navigator & DeviceHints;
  if (connection?.saveData === true || hardwareConcurrency <= WEAK_CORES) return true;
  return deviceMemory !== undefined && deviceMemory <= WEAK_MEMORY_GB;
}
