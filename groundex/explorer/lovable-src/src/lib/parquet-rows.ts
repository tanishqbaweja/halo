// Reads a Parquet file's rows in the browser with hyparquet. Import this module from an
// event handler only: the reader is not needed until someone picks a Parquet file.

/** Every row of the file as an object keyed by column name; nothing leaves the page. */
export async function parquetRows(bytes: ArrayBuffer): Promise<Record<string, unknown>[]> {
  const [{ parquetReadObjects }, { compressors }] = await Promise.all([
    import("hyparquet"),
    import("hyparquet-compressors"),
  ]);
  return parquetReadObjects({ file: bytes, compressors });
}
