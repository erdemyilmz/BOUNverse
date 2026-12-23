import {rendering24} from './rendering24';
/** Private, reversible changes. Previous renderer remains selectable without source changes. */
export const performance245=rendering24&&!(typeof location!=='undefined'&&new URLSearchParams(location.search).has('legacyPerformance245'));
export const night245=performance245&&!(typeof location!=='undefined'&&new URLSearchParams(location.search).has('legacyNight245'));
