"""RAG service for GSA Rules Pack indexing and retrieval."""
import os
import pickle
from typing import List, Dict, Tuple
import numpy as np
from openai import OpenAI
from sklearn.metrics.pairwise import cosine_similarity
from loguru import logger
from config.settings import get_settings


class GSARulesRAG:
    """RAG service for GSA Rules Pack."""
    
    def __init__(self):
        """Initialize RAG service with GSA rules."""
        self.settings = get_settings()
        self.client = OpenAI(api_key=self.settings.openai_api_key)
        self.embedding_model = self.settings.embedding_model
        self.rules_data = self._load_gsa_rules()
        self.embeddings = None
        self.index_built = False
        
    def _load_gsa_rules(self) -> List[Dict]:
        """Load the GSA Rules Pack (R1-R5)."""
        rules = [
            {
                "rule_id": "R1",
                "title": "Identity & Registry",
                "content": """Required: UEI (12 chars), DUNS (9 digits), and active SAM.gov registration.
Primary contact must have valid email and phone."""
            },
            {
                "rule_id": "R2", 
                "title": "NAICS & SIN Mapping",
                "content": """NAICS to SIN mapping subset for test:
541511 → 54151S
541512 → 54151S  
541611 → 541611
518210 → 518210C"""
            },
            {
                "rule_id": "R3",
                "title": "Past Performance", 
                "content": """At least 1 past performance ≥ $25,000 within last 36 months.
Must include customer name, value, period, and contact email."""
            },
            {
                "rule_id": "R4",
                "title": "Pricing & Catalog",
                "content": """Provide labor categories and rates in a structured sheet.
If missing rate basis or units, flag "pricing_incomplete"."""
            },
            {
                "rule_id": "R5",
                "title": "Submission Hygiene",
                "content": """All personally identifiable info must be stored in redacted form; 
only derived fields and hashes are stored by default."""
            }
        ]
        
        logger.info(f"Loaded {len(rules)} GSA rules")
        return rules
    
    def build_index(self) -> None:
        """Build vector index from GSA rules."""
        if self.index_built:
            return
            
        # Create embeddings for all rule contents
        texts = [f"{rule['title']}: {rule['content']}" for rule in self.rules_data]
        
        logger.info("Building embeddings for GSA rules using OpenAI...")
        self.embeddings = self._get_openai_embeddings(texts)
        self.index_built = True
        
        logger.info(f"Built vector index with {len(self.embeddings)} rule embeddings")
        
        # Save index to disk
        self._save_index()
    
    def _save_index(self) -> None:
        """Save vector index to disk."""
        os.makedirs(self.settings.vector_store_path, exist_ok=True)
        
        index_data = {
            'embeddings': self.embeddings,
            'rules_data': self.rules_data
        }
        
        index_file = os.path.join(self.settings.vector_store_path, 'gsa_rules_index.pkl')
        with open(index_file, 'wb') as f:
            pickle.dump(index_data, f)
        
        logger.info(f"Saved vector index to {index_file}")
    
    def _load_index(self) -> bool:
        """Load vector index from disk."""
        index_file = os.path.join(self.settings.vector_store_path, 'gsa_rules_index.pkl')
        
        if not os.path.exists(index_file):
            return False
            
        try:
            with open(index_file, 'rb') as f:
                index_data = pickle.load(f)
            
            self.embeddings = index_data['embeddings']
            self.rules_data = index_data['rules_data']
            self.index_built = True
            
            logger.info("Loaded vector index from disk")
            return True
        except Exception as e:
            logger.warning(f"Failed to load index from disk: {e}")
            return False
    
    def retrieve_rules(self, query: str, top_k: int = None) -> List[Tuple[Dict, float]]:
        """
        Retrieve relevant rules for a query.
        
        Args:
            query: Search query
            top_k: Number of top rules to retrieve
            
        Returns:
            List of (rule_dict, similarity_score) tuples
        """
        if not self.index_built:
            if not self._load_index():
                self.build_index()
        
        if top_k is None:
            top_k = self.settings.max_chunks_to_retrieve
        
        # Generate query embedding
        query_embedding = self._get_openai_embeddings([query])
        
        # Calculate similarities
        similarities = cosine_similarity(query_embedding, self.embeddings)[0]
        
        # Get top-k most similar rules
        top_indices = np.argsort(similarities)[::-1][:top_k]
        
        results = []
        for idx in top_indices:
            rule = self.rules_data[idx]
            score = similarities[idx]
            results.append((rule, score))
            
        logger.info(f"Retrieved {len(results)} rules for query: '{query[:50]}...'")
        return results
    
    def _get_openai_embeddings(self, texts: List[str]) -> np.ndarray:
        """Get embeddings from OpenAI API."""
        try:
            response = self.client.embeddings.create(
                model=self.embedding_model,
                input=texts
            )
            
            # Extract embeddings from response
            embeddings = [data.embedding for data in response.data]
            return np.array(embeddings)
            
        except Exception as e:
            logger.error(f"OpenAI embeddings failed: {e}")
            # Return zero embeddings as fallback
            return np.zeros((len(texts), 1536))  # text-embedding-3-small has 1536 dimensions
    
    def get_rule_by_id(self, rule_id: str) -> Dict:
        """Get a specific rule by ID."""
        for rule in self.rules_data:
            if rule['rule_id'] == rule_id:
                return rule
        return None
    
    def get_all_rules(self) -> List[Dict]:
        """Get all rules."""
        return self.rules_data.copy()


# Global instance
gsa_rag = GSARulesRAG()