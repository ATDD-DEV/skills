import {guide} from '../../guide.config';

// For the people who use the product. It can be published on its own.
export default guide({
  folder: 'user_guide',
  name: 'User guide',
  description: 'How to use __TITLE__, one task per page',
  port: 3000,
  url: '__URL__',
  base: '__BASE_URL__',
  internal: false,
  // A new page needs a line here
  sidebar: [{text: 'User guide', link: '/'}],
  translations: {__TRANSLATIONS__},
});
