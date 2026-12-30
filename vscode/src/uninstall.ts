// Run by VS Code, outside the editor, after Siren is uninstalled.
import * as path from "node:path";
import { removeInstalled } from "./installed";

removeInstalled(path.dirname(__dirname));
