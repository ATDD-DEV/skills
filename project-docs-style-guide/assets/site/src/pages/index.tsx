import type {ReactNode} from 'react';
import Link from '@docusaurus/Link';
import Translate from '@docusaurus/Translate';
import useDocusaurusContext from '@docusaurus/useDocusaurusContext';
import Layout from '@theme/Layout';
import Heading from '@theme/Heading';

export default function Home(): ReactNode {
  const {siteConfig} = useDocusaurusContext();
  const isPublic = Boolean(siteConfig.customFields?.public);
  return (
    <Layout title={siteConfig.title} description={siteConfig.tagline}>
      <main className="container margin-vert--xl">
        <Heading as="h1">{siteConfig.title}</Heading>
        <p className="hero__subtitle">{siteConfig.tagline}</p>
        <div className="home-links">
          <Link className="card padding--lg" to="/guide/">
            <Heading as="h2">
              <Translate id="home.guide.title">User guide</Translate>
            </Heading>
            <p>
              <Translate id="home.guide.body">How to use the application, task by task.</Translate>
            </p>
          </Link>
          {!isPublic && (
            <Link className="card padding--lg" to="/dev/">
              <Heading as="h2">
                <Translate id="home.dev.title">Developer docs</Translate>
              </Heading>
              <p>
                <Translate id="home.dev.body">Set up, understand, change and deploy the code.</Translate>
              </p>
            </Link>
          )}
        </div>
      </main>
    </Layout>
  );
}
