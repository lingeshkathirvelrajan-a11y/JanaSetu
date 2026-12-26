import React from 'react';
import { Link } from 'react-router-dom';
import { Button } from '../components/Button';
import { Card, CardContent } from '../components/Card';

export const NotFoundPage: React.FC = () => (
  <div className="max-w-lg mx-auto px-4 py-20">
    <Card>
      <CardContent className="text-center py-10">
        <p className="text-xs font-bold uppercase tracking-widest text-saffron-600">404</p>
        <h1 className="text-2xl font-bold text-navy-900 mt-2">Page not found</h1>
        <p className="text-sm text-navy-600 mt-2">
          The route you requested does not exist in this JanaSetu prototype.
        </p>
        <Link to="/" className="inline-block mt-6">
          <Button variant="primary">Return Home</Button>
        </Link>
      </CardContent>
    </Card>
  </div>
);
