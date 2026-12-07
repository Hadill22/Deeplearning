
# Multimodal Fusion Study — Movie Recommendation

## 1. Objective

The objective is to combine textual, visual, structured and collaborative information to build better movie representations for recommendation.

The project uses:
- Text: overview, tagline, keywords and genres.
- Images: movie posters.
- Structured data: release year, runtime, popularity and genres.
- Collaborative data: MovieLens user ratings.

## 2. Fusion Strategies

### 2.1 Early Fusion

Early fusion combines raw or low-level features before the prediction model.

Example:
- TF-IDF text vectors.
- Image features extracted from posters.
- Normalized numerical and categorical metadata.
- Concatenation into one feature vector.

Advantages:
- Simple architecture.
- Allows the model to learn interactions between modalities.

Limitations:
- Feature dimensions can become large.
- Different modalities require preprocessing.
- Missing modalities can affect the combined representation.

### 2.2 Late Fusion

Each modality has its own model and prediction.

The predictions are combined:

FinalScore = α × TextScore + β × ImageScore + γ × MetadataScore

Advantages:
- Independent modality models.
- Easier to handle unavailable modalities.
- Each model can be evaluated separately.

Limitations:
- Limited interaction between modalities.
- Information is combined only at prediction level.

### 2.3 Intermediate Fusion

Each modality is processed by a dedicated encoder. The resulting representations are combined in a shared neural network.

This approach allows the model to learn relationships between text, images and structured metadata.

Advantages:
- Learns modality-specific representations.
- Captures interactions between modalities.
- Supports flexible architectures.

Limitations:
- More complex training.
- Requires sufficient data and computational resources.

## 3. Selected Architecture

The proposed approach is Intermediate Fusion.

### Modality Encoders

1. Text encoder:
   - TF-IDF or a pretrained text encoder.
   - Input: overview, tagline and keywords.

2. Image encoder:
   - Pretrained CNN such as ResNet18.
   - Input: movie poster.

3. Metadata encoder:
   - Normalization of numerical features.
   - One-hot encoding of categorical features.
   - Dense neural network.

4. Collaborative encoder:
   - User and movie embedding layers.
   - Input: MovieLens user and movie identifiers.

### Fusion Layer

Let:

- T = text representation
- I = image representation
- M = metadata representation
- U = user embedding
- V = movie collaborative embedding

Each representation is projected into a common dimension.

The movie representation is:

Z = Concatenate(T, I, M, V)

The recommendation score is:

R_hat(u,i) = MLP(Concatenate(U, Z))

The MLP predicts the estimated rating of user u for movie i.

## 4. Training Objective

For explicit ratings, use Mean Squared Error:

MSE = (1/N) × Σ(r_ui - r_hat_ui)²

Where:
- r_ui is the real rating.
- r_hat_ui is the predicted rating.
- N is the number of training examples.

## 5. Missing Modalities

Missing modalities must be handled explicitly.

Possible strategies:
- Use a zero or learned missing-modality embedding.
- Add a binary availability mask.
- Exclude unavailable modalities from the fusion operation.
- Compare performance with and without missing-modality handling.

## 6. Baselines

The proposed model should be compared with:

1. Popularity-based recommendation.
2. Collaborative filtering using MovieLens ratings.
3. Text-only recommendation.
4. Image-only recommendation.
5. Metadata-only recommendation.
6. Early Fusion.
7. Late Fusion.
8. Intermediate Fusion.

## 7. Evaluation Metrics

For rating prediction:
- RMSE
- MAE

For Top-K recommendation:
- Precision@K
- Recall@K
- NDCG@K

Use the same data split and evaluation protocol for all baselines.

A temporal split can be used to avoid training on future ratings.

## 8. Experimental Limitations

The current local dataset contains:
- 100,823 MovieLens ratings.
- 20 movies in the collected TMDB catalogue.

The TMDB catalogue is a limited sample. Therefore, this dataset is not sufficient to claim reliable large-scale multimodal recommendation performance.

The architecture described here is a proposed design. No fusion model training results are claimed at this stage.

## 9. Conclusion

Intermediate Fusion is selected as the proposed architecture because it combines modality-specific representations before recommendation.

It offers a balance between independent feature extraction and cross-modal interaction.

Further experiments are required to compare the three fusion strategies quantitatively.
