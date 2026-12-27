import {guide} from '../../guide.config';

// For the people who run or change the code. It names servers, settings and weak spots: keep it off public hosts.
export default guide({
  folder: 'developer_guide',
  name: 'Developer guide',
  description: 'How to set up, understand, change and deploy __TITLE__',
  port: 3001,
  url: '__DEV_URL__',
  internal: true,
  editUrl: '__DEV_EDIT_URL__',
  // A new page needs a line here
  sidebar: [{text: 'Developer guide', link: '/'}],
});
