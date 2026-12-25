import { createServer, type Server } from "node:net";

import express from "express";
import { afterEach, describe, expect, it } from "vitest";

import { listenLocal } from "../src/listen.js";

let blocker: Server | undefined;

afterEach(() => {
  blocker?.close();
  blocker = undefined;
});

describe("listenLocal", () => {
  it("rejects when the port is already in use", async () => {
    blocker = createServer();
    await new Promise<void>((resolve) => blocker?.listen(0, "127.0.0.1", resolve));
    const address = blocker.address();
    if (address === null || typeof address === "string") throw new Error("sin puerto");

    await expect(listenLocal(express(), address.port, "127.0.0.1")).rejects.toMatchObject({ code: "EADDRINUSE" });
  });

  it("listens only on 127.0.0.1", async () => {
    const server = await listenLocal(express(), 0, "127.0.0.1");
    const address = server.address();
    server.close();
    expect(address).toMatchObject({ address: "127.0.0.1" });
  });
});
