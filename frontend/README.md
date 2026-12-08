# AI Dashboard React frontend

The React migration is in progress. The navigation shell is available and all routes display placeholders. The FastAPI scaffold currently returns placeholder data. See the [project README](../README.md) to run the Streamlit dashboard.

## Run the React scaffold

Use Node.js 24 with npm. From the repository root, run the following in PowerShell.

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open the local URL printed by Vite. From `frontend/`, run `npm.cmd run lint` to lint the source and `npm.cmd run build` to type-check and build it.
