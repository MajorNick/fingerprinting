import type { Page } from "@playwright/test";

export async function observeReads(page: Page) {
  await page.addInitScript(() => {
    const reads: string[] = [];
    Object.assign(window, { reads });
    for (const [obj, fields] of [
      [Navigator.prototype, ["platform", "vendor", "maxTouchPoints", "hardwareConcurrency", "languages"]],
      [Screen.prototype, ["width", "height", "colorDepth"]],
      [Document.prototype, ["cookie"]],
    ] as const) {
      for (const field of fields) {
        const descriptor = Object.getOwnPropertyDescriptor(obj, field)!;
        Object.defineProperty(obj, field, {
          ...descriptor, get() { reads.push(field); return descriptor.get!.call(this); },
        });
      }
    }
    const getContext = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = new Proxy(getContext, {
      apply(fn, self, args) { reads.push("drawing"); return Reflect.apply(fn, self, args); },
    });
  });
}
