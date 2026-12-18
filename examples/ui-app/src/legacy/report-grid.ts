import { AgGridVue } from 'ag-grid-vue3'
import { ClientSideRowModelModule, ModuleRegistry } from 'ag-grid-enterprise'

ModuleRegistry.registerModules([ClientSideRowModelModule])
export { AgGridVue }
