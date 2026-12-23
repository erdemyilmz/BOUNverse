import {publicSite} from './site';
export const rendering24=!publicSite&&!new URLSearchParams(globalThis.location?.search).has('legacyRendering24');
