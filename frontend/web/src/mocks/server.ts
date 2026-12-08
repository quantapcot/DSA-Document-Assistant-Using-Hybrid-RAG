import { setupServer } from "msw/node";
import { handlers } from "@/mocks/handlers";
import { authHandlers } from "@/test/auth-handlers";

export const server = setupServer(...handlers, ...authHandlers);
