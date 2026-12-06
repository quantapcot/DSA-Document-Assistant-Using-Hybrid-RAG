import { builtinEnvironments, type Environment } from "vitest/environments";

export default <Environment>{
  name: "jsdom-native-webapi",
  transformMode: "web",
  async setup(global, options) {
    const nativeAbortController = global.AbortController;
    const nativeAbortSignal = global.AbortSignal;
    const nativeFormData = global.FormData;
    const nativeFile = global.File;
    const nativeBlob = global.Blob;

    const jsdomEnv = await builtinEnvironments.jsdom.setup(global, options);

    if (nativeAbortController) global.AbortController = nativeAbortController;
    if (nativeAbortSignal) global.AbortSignal = nativeAbortSignal;
    if (nativeFormData) global.FormData = nativeFormData;
    if (nativeFile) global.File = nativeFile;
    if (nativeBlob) global.Blob = nativeBlob;

    return {
      async teardown(teardownGlobal) {
        await jsdomEnv.teardown(teardownGlobal);
      },
    };
  },
};
